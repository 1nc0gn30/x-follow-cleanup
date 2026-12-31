"""Classify accounts you follow by reciprocity, not by volume."""

from __future__ import annotations

from x_follow_cleanup.config import CleanupConfig
from x_follow_cleanup.models import Account, Classification, EngagementSignals


def _norm(value: str) -> str:
    return value.strip().lstrip("@").lower()


def _engagement_bits(signals: EngagementSignals, config: CleanupConfig) -> list[str]:
    bits: list[str] = []
    if config.count_likes_as_engagement and signals.likes_on_your_posts:
        bits.append(f"{signals.likes_on_your_posts} like(s) on your posts")
    unprompted_replies = signals.unprompted_replies
    if unprompted_replies == 0 and signals.prompted_replies == 0:
        unprompted_replies = signals.replies_on_your_posts
    if unprompted_replies:
        bits.append(f"{unprompted_replies} unprompted reply(ies)")
    if signals.reposts_of_your_posts:
        bits.append(f"{signals.reposts_of_your_posts} repost(s)")
    if signals.quotes_of_your_posts:
        bits.append(f"{signals.quotes_of_your_posts} quote(s)")
    if signals.unprompted_mentions:
        bits.append(f"{signals.unprompted_mentions} unprompted mention(s)")
    if signals.dms_from_them:
        bits.append(f"{signals.dms_from_them} DM(s)")
    return bits


def classify_one(
    account: Account,
    signals: EngagementSignals | None,
    *,
    allowlist: set[str],
    self_ids: set[str],
    config: CleanupConfig,
    self_usernames: set[str] | None = None,
) -> Classification:
    username = _norm(account.username)
    self_usernames = {_norm(name) for name in (self_usernames or set())}
    allow = {_norm(item) for item in allowlist}

    if account.id in self_ids or username in self_usernames:
        return Classification(
            account_id=account.id,
            username=account.username,
            name=account.name,
            category="KEEP_PROTECTED",
            reason="Own account; never unfollow, remove, or block yourself.",
            follows_you=account.follows_you,
        )

    if username in allow or account.id in allowlist:
        return Classification(
            account_id=account.id,
            username=account.username,
            name=account.name,
            category="KEEP_PROTECTED",
            reason="On the protected allowlist.",
            follows_you=account.follows_you,
        )

    if signals is None or not signals.signals_complete:
        return Classification(
            account_id=account.id,
            username=account.username,
            name=account.name,
            category="USER_DECIDES",
            reason="Engagement signals are incomplete; when in doubt, keep.",
            follows_you=account.follows_you,
        )

    reciprocity = signals.unprompted_total(count_likes=config.count_likes_as_engagement)
    if config.prompted_counts_as_reciprocity:
        reciprocity += signals.prompted_replies

    if reciprocity >= config.min_unprompted_engagements:
        bits = _engagement_bits(signals, config)
        detail = ", ".join(bits) if bits else "recorded engagement"
        return Classification(
            account_id=account.id,
            username=account.username,
            name=account.name,
            category="KEEP_ENGAGED",
            reason=f"They have engaged with you: {detail}.",
            follows_you=account.follows_you,
            reciprocity_score=reciprocity,
        )

    if 0 < reciprocity < config.min_unprompted_engagements:
        return Classification(
            account_id=account.id,
            username=account.username,
            name=account.name,
            category="USER_DECIDES",
            reason=(
                f"They have {reciprocity} unprompted engagement(s), below the "
                f"configured minimum of {config.min_unprompted_engagements}."
            ),
            follows_you=account.follows_you,
            reciprocity_score=reciprocity,
        )

    prompted_only = signals.prompted_replies > 0 or (
        signals.replies_on_your_posts > 0 and signals.unprompted_replies == 0
    )
    if prompted_only and not config.prompted_counts_as_reciprocity:
        return Classification(
            account_id=account.id,
            username=account.username,
            name=account.name,
            category="USER_DECIDES",
            reason=(
                "They only replied after you tagged, mentioned, or boosted them. "
                "Prompted replies do not count as reciprocity."
            ),
            follows_you=account.follows_you,
        )

    if account.is_company:
        return Classification(
            account_id=account.id,
            username=account.username,
            name=account.name,
            category="USER_DECIDES",
            reason="Company or brand account with no recorded engagement; review before any change.",
            follows_you=account.follows_you,
        )

    if account.is_hiring_target:
        return Classification(
            account_id=account.id,
            username=account.username,
            name=account.name,
            category="USER_DECIDES",
            reason="Hiring target with no recorded engagement; review before any change.",
            follows_you=account.follows_you,
        )

    if account.in_group_chat:
        return Classification(
            account_id=account.id,
            username=account.username,
            name=account.name,
            category="USER_DECIDES",
            reason="Group-chat member with no public engagement on your posts; mixed signals, so you decide.",
            follows_you=account.follows_you,
        )

    if account.follows_you and config.mutual_follow_without_engagement == "user_decides":
        return Classification(
            account_id=account.id,
            username=account.username,
            name=account.name,
            category="USER_DECIDES",
            reason="They follow you back but have never engaged, mentioned, or DM'd; review before unfollowing.",
            follows_you=True,
        )

    follow_clause = (
        "they do not follow you back"
        if not account.follows_you
        else "the follow is mutual but they have never engaged"
    )
    return Classification(
        account_id=account.id,
        username=account.username,
        name=account.name,
        category="CANDIDATE",
        reason=(
            "One-sided relationship: you follow them, "
            f"{follow_clause}, and they have never liked, replied, reposted, "
            "quoted, mentioned, or DM'd."
        ),
        follows_you=account.follows_you,
    )


def classify_following(
    accounts: list[Account],
    *,
    signals_by_id: dict[str, EngagementSignals],
    allowlist: set[str],
    self_ids: set[str],
    config: CleanupConfig,
    self_usernames: set[str] | None = None,
) -> list[Classification]:
    results: list[Classification] = []
    for account in accounts:
        if not account.you_follow:
            continue
        signals = signals_by_id.get(account.id) or signals_by_id.get(_norm(account.username))
        results.append(
            classify_one(
                account,
                signals,
                allowlist=allowlist,
                self_ids=self_ids,
                config=config,
                self_usernames=self_usernames,
            )
        )
    return results
