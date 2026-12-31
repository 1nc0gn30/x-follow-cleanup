"""Command-line interface for classification, review queues, and daily batches."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from x_follow_cleanup.classify import classify_following
from x_follow_cleanup.config import CleanupConfig
from x_follow_cleanup.followers import audit_followers
from x_follow_cleanup.io import (
    load_accounts,
    load_allowlist,
    load_followers,
    load_signals,
    write_json,
)
from x_follow_cleanup.models import Classification, FollowerFlag
from x_follow_cleanup.queue import (
    append_done_log,
    approve_queue_items,
    build_review_queue,
    count_done_today,
    load_done_ids,
    plan_daily_batch,
    reject_queue_items,
    should_stop_run,
)

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"


def _self_ids(values: list[str] | None) -> set[str]:
    return {str(value) for value in (values or []) if str(value).strip()}


def _merge_follows_you(following, followers) -> None:
    follower_ids = {item.id for item in followers}
    follower_names = {item.username.lower() for item in followers}
    for account in following:
        if account.id in follower_ids or account.username.lower() in follower_names:
            account.follows_you = True


def cmd_classify(args: argparse.Namespace) -> int:
    config = CleanupConfig.load(args.config)
    following = load_accounts(args.following, you_follow=True)
    followers = load_followers(args.followers) if args.followers else []
    _merge_follows_you(following, followers)
    signals = load_signals(args.signals) if args.signals else {}
    allowlist = load_allowlist(args.allowlist)
    results = classify_following(
        following,
        signals_by_id=signals,
        allowlist=allowlist,
        self_ids=_self_ids(args.self_id),
        config=config,
        self_usernames=set(args.self_username or []),
    )
    write_json(args.out, [row.to_dict() for row in results])
    print(f"Wrote {len(results)} classified accounts to {args.out}")
    return 0


def cmd_audit_followers(args: argparse.Namespace) -> int:
    config = CleanupConfig.load(args.config)
    followers = load_followers(args.followers)
    flags = audit_followers(
        followers,
        self_ids=_self_ids(args.self_id),
        config=config,
        self_usernames=set(args.self_username or []),
    )
    write_json(args.out, [flag.to_dict() for flag in flags])
    print(f"Wrote {len(flags)} follower suggestions to {args.out}")
    return 0


def _load_classified(path: str) -> list[Classification]:
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    results = []
    for row in rows:
        results.append(
            Classification(
                account_id=str(row["account_id"]),
                username=row.get("username", ""),
                name=row.get("name", ""),
                category=row["category"],
                reason=row.get("reason", ""),
                follows_you=bool(row.get("follows_you", False)),
                reciprocity_score=int(row.get("reciprocity_score") or 0),
            )
        )
    return results


def _load_flags(path: str | None) -> list[FollowerFlag]:
    if not path:
        return []
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    flags = []
    for row in rows:
        flags.append(
            FollowerFlag(
                account_id=str(row["account_id"]),
                username=row.get("username", ""),
                suggestion=row.get("suggestion", "remove"),
                reasons=list(row.get("reasons") or []),
                automatic=False,
                score=int(row.get("score") or 0),
            )
        )
    return flags


def cmd_build_queue(args: argparse.Namespace) -> int:
    classified = _load_classified(args.classified)
    flags = _load_flags(args.follower_flags)
    queue = build_review_queue(classified, flags, self_ids=_self_ids(args.self_id))
    write_json(args.out, queue)
    print(f"Wrote {len(queue['items'])} review items to {args.out}")
    print("Nothing will be unfollowed until you approve items in this queue.")
    return 0


def cmd_approve(args: argparse.Namespace) -> int:
    queue = json.loads(Path(args.queue).read_text(encoding="utf-8"))
    ids = [item.strip() for item in (args.ids or "").split(",") if item.strip()]
    if args.ids_file:
        ids.extend(
            line.strip()
            for line in Path(args.ids_file).read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        )
    if args.reject:
        reject_queue_items(queue, ids)
    else:
        approve_queue_items(queue, ids)
    write_json(args.queue, queue)
    verb = "Rejected" if args.reject else "Approved"
    print(f"{verb} {len(ids)} queue id(s) in {args.queue}")
    return 0


def cmd_plan_batch(args: argparse.Namespace) -> int:
    config = CleanupConfig.load(args.config)
    queue = json.loads(Path(args.queue).read_text(encoding="utf-8"))
    done_ids = load_done_ids(args.done_log) if args.done_log else set()
    already = count_done_today(args.done_log) if args.done_log else 0
    protected = set()
    if args.classified:
        for row in _load_classified(args.classified):
            if row.category == "KEEP_PROTECTED":
                protected.add(row.account_id)
    batch = plan_daily_batch(
        queue,
        done_ids=done_ids,
        config=config,
        already_done_today=already,
        self_ids=_self_ids(args.self_id),
        protected_ids=protected,
    )
    write_json(args.out, batch)
    if batch["blocked_reason"]:
        print(batch["blocked_reason"])
    print(f"Planned {len(batch['items'])} unfollow(s); wait {batch['spacing_minutes']} minutes between each.")
    return 0


def cmd_record(args: argparse.Namespace) -> int:
    append_done_log(
        args.done_log,
        {
            "account_id": args.id,
            "username": args.username or "",
            "action": args.action,
            "status": args.status,
            "note": args.note or "",
        },
    )
    print(f"Appended {args.action} for {args.id} to {args.done_log}")
    return 0


def cmd_stop_check(args: argparse.Namespace) -> int:
    stop = should_stop_run(http_status=args.http_status, warning_text=args.warning or "")
    print("STOP" if stop else "CONTINUE")
    return 2 if stop else 0


def cmd_sample_run(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    classify_ns = argparse.Namespace(
        following=str(EXAMPLES / "following.sample.json"),
        followers=str(EXAMPLES / "followers.sample.json"),
        signals=str(EXAMPLES / "signals.sample.json"),
        allowlist=str(EXAMPLES / "allowlist.example.txt"),
        config=str(EXAMPLES / "config.example.json"),
        self_id=["9000"],
        self_username=["sample_self"],
        out=str(out_dir / "classified.json"),
    )
    audit_ns = argparse.Namespace(
        followers=str(EXAMPLES / "followers.sample.json"),
        config=str(EXAMPLES / "config.example.json"),
        self_id=["9000"],
        self_username=["sample_self"],
        out=str(out_dir / "follower-flags.json"),
    )
    cmd_classify(classify_ns)
    cmd_audit_followers(audit_ns)
    queue_ns = argparse.Namespace(
        classified=str(out_dir / "classified.json"),
        follower_flags=str(out_dir / "follower-flags.json"),
        self_id=["9000"],
        out=str(out_dir / "queue.json"),
    )
    cmd_build_queue(queue_ns)
    print(f"Sample run complete in {out_dir}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="x-follow-cleanup",
        description="Review-first cleanup of one-sided X follows.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    classify = sub.add_parser("classify", help="Classify accounts you follow")
    classify.add_argument("--following", required=True)
    classify.add_argument("--followers")
    classify.add_argument("--signals")
    classify.add_argument("--allowlist")
    classify.add_argument("--config")
    classify.add_argument("--self-id", action="append", default=[])
    classify.add_argument("--self-username", action="append", default=[])
    classify.add_argument("--out", required=True)
    classify.set_defaults(func=cmd_classify)

    audit = sub.add_parser("audit-followers", help="Flag likely spam or bot followers")
    audit.add_argument("--followers", required=True)
    audit.add_argument("--config")
    audit.add_argument("--self-id", action="append", default=[])
    audit.add_argument("--self-username", action="append", default=[])
    audit.add_argument("--out", required=True)
    audit.set_defaults(func=cmd_audit_followers)

    queue = sub.add_parser("build-queue", help="Write a review-first queue file")
    queue.add_argument("--classified", required=True)
    queue.add_argument("--follower-flags")
    queue.add_argument("--self-id", action="append", default=[])
    queue.add_argument("--out", required=True)
    queue.set_defaults(func=cmd_build_queue)

    approve = sub.add_parser("approve", help="Approve or reject queue items")
    approve.add_argument("--queue", required=True)
    approve.add_argument("--ids", default="")
    approve.add_argument("--ids-file")
    approve.add_argument("--reject", action="store_true")
    approve.set_defaults(func=cmd_approve)

    plan = sub.add_parser("plan-batch", help="Plan today's approved unfollow batch")
    plan.add_argument("--queue", required=True)
    plan.add_argument("--done-log")
    plan.add_argument("--classified")
    plan.add_argument("--config")
    plan.add_argument("--self-id", action="append", default=[])
    plan.add_argument("--out", required=True)
    plan.set_defaults(func=cmd_plan_batch)

    record = sub.add_parser("record", help="Append one result to the done log")
    record.add_argument("--done-log", required=True)
    record.add_argument("--id", required=True)
    record.add_argument("--username")
    record.add_argument("--action", default="unfollow")
    record.add_argument("--status", default="ok")
    record.add_argument("--note")
    record.set_defaults(func=cmd_record)

    stop = sub.add_parser("stop-check", help="Return STOP on 429 or lock/spam warnings")
    stop.add_argument("--http-status", type=int)
    stop.add_argument("--warning", default="")
    stop.set_defaults(func=cmd_stop_check)

    sample = sub.add_parser("sample-run", help="Run the synthetic example data end to end")
    sample.add_argument("--out-dir", default=str(EXAMPLES / "sample-output"))
    sample.set_defaults(func=cmd_sample_run)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except Exception as exc:  # pragma: no cover - CLI surface
        print(f"error: {exc}", file=sys.stderr)
        return 1
