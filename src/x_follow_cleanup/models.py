"""Shared data shapes for accounts, signals, and classification results."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y"}:
        return True
    if text in {"0", "false", "no", "n"}:
        return False
    return default


def _as_int(value: Any, default: int = 0) -> int:
    if value is None or value == "":
        return default
    return int(value)


@dataclass
class Account:
    id: str
    username: str
    name: str = ""
    follows_you: bool = False
    you_follow: bool = True
    is_company: bool = False
    is_hiring_target: bool = False
    in_group_chat: bool = False

    @classmethod
    def from_mapping(cls, raw: dict[str, Any], *, you_follow: bool = True) -> "Account":
        username = str(raw.get("username") or raw.get("handle") or "").lstrip("@")
        return cls(
            id=str(raw.get("id") or raw.get("account_id") or username),
            username=username,
            name=str(raw.get("name") or ""),
            follows_you=_as_bool(raw.get("follows_you"), False),
            you_follow=_as_bool(raw.get("you_follow"), you_follow),
            is_company=_as_bool(raw.get("is_company"), False),
            is_hiring_target=_as_bool(raw.get("is_hiring_target"), False),
            in_group_chat=_as_bool(raw.get("in_group_chat"), False),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EngagementSignals:
    account_id: str
    likes_on_your_posts: int = 0
    replies_on_your_posts: int = 0
    reposts_of_your_posts: int = 0
    quotes_of_your_posts: int = 0
    unprompted_mentions: int = 0
    unprompted_replies: int = 0
    prompted_replies: int = 0
    dms_from_them: int = 0
    signals_complete: bool = True

    @classmethod
    def from_mapping(cls, account_id: str, raw: dict[str, Any] | None) -> "EngagementSignals":
        raw = raw or {}
        complete_default = True if raw else False
        return cls(
            account_id=str(account_id),
            likes_on_your_posts=_as_int(raw.get("likes_on_your_posts")),
            replies_on_your_posts=_as_int(raw.get("replies_on_your_posts")),
            reposts_of_your_posts=_as_int(raw.get("reposts_of_your_posts")),
            quotes_of_your_posts=_as_int(raw.get("quotes_of_your_posts")),
            unprompted_mentions=_as_int(raw.get("unprompted_mentions")),
            unprompted_replies=_as_int(raw.get("unprompted_replies")),
            prompted_replies=_as_int(raw.get("prompted_replies")),
            dms_from_them=_as_int(raw.get("dms_from_them")),
            signals_complete=_as_bool(raw.get("signals_complete"), complete_default),
        )

    def unprompted_total(self, *, count_likes: bool = True) -> int:
        likes = self.likes_on_your_posts if count_likes else 0
        replies = self.unprompted_replies
        if replies == 0 and self.prompted_replies == 0:
            replies = self.replies_on_your_posts
        return (
            likes
            + replies
            + self.reposts_of_your_posts
            + self.quotes_of_your_posts
            + self.unprompted_mentions
            + self.dms_from_them
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Classification:
    account_id: str
    username: str
    name: str
    category: str
    reason: str
    follows_you: bool = False
    reciprocity_score: int = 0
    extras: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        extras = payload.pop("extras")
        payload.update(extras)
        return payload


@dataclass
class FollowerProfile:
    id: str
    username: str
    name: str = ""
    description: str = ""
    profile_image_url: str = ""
    default_profile_image: bool = False
    tweet_count: int = 0
    followers_count: int = 0
    following_count: int = 0
    created_at: str = ""
    protected: bool = False

    @classmethod
    def from_mapping(cls, raw: dict[str, Any]) -> "FollowerProfile":
        metrics = raw.get("public_metrics") or {}
        image = str(raw.get("profile_image_url") or "")
        default_image = _as_bool(raw.get("default_profile_image"), False)
        if not default_image and "default_profile" in image:
            default_image = True
        username = str(raw.get("username") or raw.get("handle") or "").lstrip("@")
        return cls(
            id=str(raw.get("id") or raw.get("account_id") or username),
            username=username,
            name=str(raw.get("name") or ""),
            description=str(raw.get("description") or raw.get("bio") or ""),
            profile_image_url=image,
            default_profile_image=default_image,
            tweet_count=_as_int(raw.get("tweet_count", metrics.get("tweet_count"))),
            followers_count=_as_int(raw.get("followers_count", metrics.get("followers_count"))),
            following_count=_as_int(raw.get("following_count", metrics.get("following_count"))),
            created_at=str(raw.get("created_at") or ""),
            protected=_as_bool(raw.get("protected"), False),
        )


@dataclass
class FollowerFlag:
    account_id: str
    username: str
    suggestion: str
    reasons: list[str]
    automatic: bool = False
    score: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
