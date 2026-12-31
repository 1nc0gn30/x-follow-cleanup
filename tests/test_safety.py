"""Review-first queue, daily cap, done log, and stop-on-warning rules."""

import json
from pathlib import Path

from x_follow_cleanup.config import CleanupConfig
from x_follow_cleanup.queue import (
    append_done_log,
    approve_queue_items,
    build_review_queue,
    load_done_ids,
    plan_daily_batch,
    should_stop_run,
)
from x_follow_cleanup.models import Classification, FollowerFlag


def _candidate(account_id: str, username: str) -> Classification:
    return Classification(
        account_id=account_id,
        username=username,
        name=username,
        category="CANDIDATE",
        reason="One-sided follow: never engaged, mentioned, or DM'd.",
        follows_you=False,
    )


def test_build_queue_starts_pending_review_and_excludes_keep_rows():
    classified = [
        _candidate("1", "quiet_a"),
        Classification(
            account_id="2",
            username="engaged_b",
            name="engaged_b",
            category="KEEP_ENGAGED",
            reason="Liked your posts.",
            follows_you=True,
        ),
        Classification(
            account_id="3",
            username="border_c",
            name="border_c",
            category="USER_DECIDES",
            reason="Company account with no engagement.",
            follows_you=False,
        ),
    ]
    queue = build_review_queue(classified, follower_flags=[], self_ids=set())
    statuses = {item["account_id"]: item["status"] for item in queue["items"]}
    actions = {item["account_id"]: item["action"] for item in queue["items"]}
    assert statuses["1"] == "pending_review"
    assert actions["1"] == "unfollow"
    assert "2" not in statuses
    assert statuses["3"] == "pending_review"
    assert actions["3"] == "review"


def test_plan_batch_refuses_unapproved_items(tmp_path: Path):
    queue = build_review_queue([_candidate("1", "quiet_a")], [], self_ids=set())
    batch = plan_daily_batch(
        queue,
        done_ids=set(),
        config=CleanupConfig(),
        already_done_today=0,
    )
    assert batch["items"] == []
    assert batch["blocked_reason"]


def test_approve_then_plan_respects_daily_cap():
    classified = [_candidate(str(i), f"quiet_{i}") for i in range(1, 21)]
    queue = build_review_queue(classified, [], self_ids=set())
    approve_queue_items(queue, [str(i) for i in range(1, 21)])
    batch = plan_daily_batch(
        queue,
        done_ids=set(),
        config=CleanupConfig(daily_unfollow_cap=15),
        already_done_today=0,
    )
    assert len(batch["items"]) == 15
    assert all(item["status"] == "approved" for item in batch["items"])
    assert batch["spacing_minutes"] >= 3


def test_plan_batch_skips_done_log_and_protected_and_self():
    classified = [
        _candidate("1", "quiet_a"),
        _candidate("2", "quiet_b"),
        Classification(
            account_id="3",
            username="trusted",
            name="trusted",
            category="KEEP_PROTECTED",
            reason="On the allowlist.",
            follows_you=True,
        ),
        _candidate("9999", "my_own_alt"),
    ]
    queue = build_review_queue(classified, [], self_ids={"9999"})
    approve_queue_items(queue, ["1", "2", "3", "9999"])
    batch = plan_daily_batch(
        queue,
        done_ids={"1"},
        config=CleanupConfig(),
        already_done_today=0,
        self_ids={"9999"},
        protected_ids={"3"},
    )
    ids = [item["account_id"] for item in batch["items"]]
    assert ids == ["2"]


def test_done_log_is_append_only(tmp_path: Path):
    log_path = tmp_path / "done.jsonl"
    append_done_log(log_path, {"account_id": "1", "action": "unfollow", "status": "ok"})
    append_done_log(log_path, {"account_id": "2", "action": "unfollow", "status": "ok"})
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["account_id"] == "1"
    assert load_done_ids(log_path) == {"1", "2"}


def test_stop_on_rate_limit_or_lock_warning():
    assert should_stop_run(http_status=429, warning_text="") is True
    assert should_stop_run(http_status=200, warning_text="account locked") is True
    assert should_stop_run(http_status=200, warning_text="spam warning") is True
    assert should_stop_run(http_status=200, warning_text="") is False


def test_follower_flags_enter_queue_as_suggestions_only():
    flags = [
        FollowerFlag(
            account_id="2002",
            username="egg_bot",
            suggestion="block",
            reasons=["default avatar", "no posts"],
            automatic=False,
        )
    ]
    queue = build_review_queue([], flags, self_ids=set())
    item = queue["items"][0]
    assert item["action"] in {"suggest_remove_follower", "suggest_block_follower"}
    assert item["status"] == "pending_review"
    assert item["automatic"] is False
