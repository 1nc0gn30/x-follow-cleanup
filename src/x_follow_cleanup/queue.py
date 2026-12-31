"""Review-first queues, daily batches, and an append-only done log."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from x_follow_cleanup.config import CleanupConfig
from x_follow_cleanup.models import Classification, FollowerFlag

STOP_PHRASES = (
    "rate limit",
    "too many requests",
    "account locked",
    "account lock",
    "temporarily locked",
    "spam warning",
    "unusual activity",
    "suspended",
    "could not authenticate",
)


def build_review_queue(
    classified: list[Classification],
    follower_flags: list[FollowerFlag],
    *,
    self_ids: set[str],
) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    for row in classified:
        if row.account_id in self_ids:
            continue
        if row.category == "CANDIDATE":
            action = "unfollow"
        elif row.category == "USER_DECIDES":
            action = "review"
        else:
            continue
        items.append(
            {
                "account_id": row.account_id,
                "username": row.username,
                "name": row.name,
                "category": row.category,
                "reason": row.reason,
                "action": action,
                "status": "pending_review",
                "automatic": False,
            }
        )
    for flag in follower_flags:
        if flag.account_id in self_ids:
            continue
        action = (
            "suggest_block_follower"
            if flag.suggestion == "block"
            else "suggest_remove_follower"
        )
        items.append(
            {
                "account_id": flag.account_id,
                "username": flag.username,
                "name": "",
                "category": "FOLLOWER_FLAG",
                "reason": "; ".join(flag.reasons),
                "action": action,
                "status": "pending_review",
                "automatic": False,
            }
        )
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "review_first": True,
        "items": items,
    }


def approve_queue_items(queue: dict[str, Any], account_ids: list[str]) -> dict[str, Any]:
    wanted = {str(item) for item in account_ids}
    for item in queue.get("items", []):
        if str(item.get("account_id")) in wanted and item.get("status") == "pending_review":
            item["status"] = "approved"
    return queue


def reject_queue_items(queue: dict[str, Any], account_ids: list[str]) -> dict[str, Any]:
    wanted = {str(item) for item in account_ids}
    for item in queue.get("items", []):
        if str(item.get("account_id")) in wanted:
            item["status"] = "rejected"
    return queue


def plan_daily_batch(
    queue: dict[str, Any],
    *,
    done_ids: set[str],
    config: CleanupConfig,
    already_done_today: int = 0,
    self_ids: set[str] | None = None,
    protected_ids: set[str] | None = None,
    actions: set[str] | None = None,
) -> dict[str, Any]:
    self_ids = self_ids or set()
    protected_ids = protected_ids or set()
    actions = actions or {"unfollow"}
    remaining = max(config.daily_unfollow_cap - already_done_today, 0)
    approved = []
    pending = 0
    for item in queue.get("items", []):
        account_id = str(item.get("account_id"))
        if item.get("action") not in actions:
            continue
        if item.get("status") == "pending_review":
            pending += 1
            continue
        if item.get("status") != "approved":
            continue
        if account_id in done_ids or account_id in self_ids or account_id in protected_ids:
            continue
        if item.get("category") == "KEEP_PROTECTED":
            continue
        approved.append(item)

    blocked_reason = ""
    if remaining == 0:
        blocked_reason = "Daily cap reached. Resume tomorrow."
        approved = []
    elif not approved:
        if pending:
            blocked_reason = (
                "No approved items. Review the queue and approve accounts before any unfollow."
            )
        else:
            blocked_reason = "No remaining approved unfollow items."

    batch_items = approved[:remaining]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "daily_cap": config.daily_unfollow_cap,
        "already_done_today": already_done_today,
        "spacing_minutes": config.min_spacing_minutes,
        "blocked_reason": blocked_reason,
        "items": batch_items,
        "review_first": True,
    }


def append_done_log(path: str | Path, record: dict[str, Any]) -> None:
    log_path = Path(path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(record)
    payload.setdefault("recorded_at", datetime.now(timezone.utc).isoformat())
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=True) + "\n")


def load_done_ids(path: str | Path) -> set[str]:
    log_path = Path(path)
    if not log_path.exists():
        return set()
    done: set[str] = set()
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("status") in {None, "ok", "done", "skipped"}:
            account_id = row.get("account_id")
            if account_id:
                done.add(str(account_id))
    return done


def count_done_today(path: str | Path, *, today: str | None = None) -> int:
    log_path = Path(path)
    if not log_path.exists():
        return 0
    day = today or datetime.now(timezone.utc).date().isoformat()
    count = 0
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        recorded = str(row.get("recorded_at") or "")
        if recorded.startswith(day) and row.get("action") == "unfollow" and row.get("status") in {
            None,
            "ok",
            "done",
        }:
            count += 1
    return count


def should_stop_run(*, http_status: int | None = None, warning_text: str = "") -> bool:
    if http_status == 429:
        return True
    text = (warning_text or "").lower()
    return any(phrase in text for phrase in STOP_PHRASES)
