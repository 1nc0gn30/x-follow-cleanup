"""Configurable thresholds and safety defaults."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any


@dataclass
class CleanupConfig:
    min_unprompted_engagements: int = 1
    count_likes_as_engagement: bool = True
    prompted_counts_as_reciprocity: bool = False
    mutual_follow_without_engagement: str = "user_decides"
    daily_unfollow_cap: int = 15
    daily_follower_action_cap: int = 10
    min_spacing_minutes: int = 5
    follower_flag_min_score: int = 3
    follower_block_min_score: int = 6
    new_account_days: int = 30
    mass_follow_following_min: int = 500
    mass_follow_followers_max: int = 20

    @classmethod
    def from_mapping(cls, raw: dict[str, Any] | None) -> "CleanupConfig":
        raw = raw or {}
        allowed = {item.name for item in fields(cls)}
        kwargs = {key: raw[key] for key in raw if key in allowed}
        return cls(**kwargs)

    @classmethod
    def load(cls, path: str | Path | None) -> "CleanupConfig":
        if not path:
            return cls()
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Config file must be a JSON object")
        return cls.from_mapping(data)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
