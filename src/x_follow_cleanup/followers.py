"""Flag likely spam or bot followers. Suggestions only; never automatic."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from x_follow_cleanup.config import CleanupConfig
from x_follow_cleanup.models import FollowerFlag, FollowerProfile

SPAM_BIO_PATTERNS = [
    r"\bcrypto\b",
    r"\bgiveaway\b",
    r"\bairdrop\b",
    r"\btelegram\b",
    r"\bwhats?app\b",
    r"\bdm (me|for)\b",
    r"\bfree (followers|promo|nft)\b",
    r"\bclaim your\b",
    r"\b100%\s*profit\b",
    r"\bsignal(s)? group\b",
    r"\bonlyfans\b",
    r"\bforex\b",
    r"\binvestment platform\b",
]

RANDOM_HANDLE = re.compile(r"^[a-z]*\d[a-z0-9]{5,}$", re.IGNORECASE)


def _parse_created(value: str) -> datetime | None:
    if not value:
        return None
    text = value.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _spammy_bio(description: str) -> bool:
    text = description.lower()
    return any(re.search(pattern, text) for pattern in SPAM_BIO_PATTERNS)


def score_follower(follower: FollowerProfile, config: CleanupConfig) -> FollowerFlag | None:
    reasons: list[str] = []
    score = 0

    if follower.default_profile_image:
        reasons.append("default avatar")
        score += 2
    if follower.tweet_count == 0:
        reasons.append("no posts")
        score += 2
    if not follower.description.strip() and follower.default_profile_image:
        reasons.append("empty bio")
        score += 1
    if _spammy_bio(follower.description):
        reasons.append("spammy bio")
        score += 3
    if (
        follower.following_count >= config.mass_follow_following_min
        and follower.followers_count <= config.mass_follow_followers_max
    ):
        reasons.append("follows many accounts and has few followers")
        score += 2
    created = _parse_created(follower.created_at)
    if created is not None:
        age_days = (datetime.now(timezone.utc) - created).days
        if age_days <= config.new_account_days:
            reasons.append("very new account")
            score += 1
    handle = follower.username or ""
    if RANDOM_HANDLE.match(handle) and follower.tweet_count <= 3:
        reasons.append("handle looks auto-generated")
        score += 1

    if score < config.follower_flag_min_score:
        return None

    suggestion = "block" if score >= config.follower_block_min_score else "remove"
    return FollowerFlag(
        account_id=follower.id,
        username=follower.username,
        suggestion=suggestion,
        reasons=reasons,
        automatic=False,
        score=score,
    )


def audit_followers(
    followers: list[FollowerProfile],
    *,
    self_ids: set[str],
    config: CleanupConfig,
    self_usernames: set[str] | None = None,
) -> list[FollowerFlag]:
    self_usernames = {name.strip().lstrip("@").lower() for name in (self_usernames or set())}
    flags: list[FollowerFlag] = []
    for follower in followers:
        username = follower.username.strip().lstrip("@").lower()
        if follower.id in self_ids or username in self_usernames:
            continue
        flag = score_follower(follower, config)
        if flag is not None:
            flags.append(flag)
    return flags
