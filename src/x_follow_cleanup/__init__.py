"""Gradual, review-first cleanup of one-sided X follows."""

from x_follow_cleanup.classify import classify_following, classify_one
from x_follow_cleanup.config import CleanupConfig
from x_follow_cleanup.followers import audit_followers, score_follower

__all__ = [
    "CleanupConfig",
    "audit_followers",
    "classify_following",
    "classify_one",
    "score_follower",
]

__version__ = "0.1.0"
