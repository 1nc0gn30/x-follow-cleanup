"""Follower-side audit only suggests; it never auto-removes."""

from x_follow_cleanup.config import CleanupConfig
from x_follow_cleanup.followers import audit_followers, score_follower
from x_follow_cleanup.models import FollowerProfile


def _follower(**kwargs) -> FollowerProfile:
    defaults = {
        "id": "2001",
        "username": "real_reader",
        "name": "Real Reader",
        "description": "Writes about local trails.",
        "profile_image_url": "https://example.invalid/avatar/real_reader.jpg",
        "default_profile_image": False,
        "tweet_count": 42,
        "followers_count": 80,
        "following_count": 90,
        "created_at": "2020-01-01T00:00:00.000Z",
        "protected": False,
    }
    defaults.update(kwargs)
    return FollowerProfile(**defaults)


def test_healthy_follower_is_not_flagged():
    flag = score_follower(_follower(), CleanupConfig())
    assert flag is None


def test_default_avatar_and_no_posts_is_flagged_as_suggestion():
    flag = score_follower(
        _follower(
            username="blank_egg",
            default_profile_image=True,
            tweet_count=0,
            description="",
        ),
        CleanupConfig(),
    )
    assert flag is not None
    assert flag.suggestion in {"remove", "block"}
    assert flag.automatic is False
    reasons = " ".join(flag.reasons).lower()
    assert "avatar" in reasons or "photo" in reasons
    assert "post" in reasons


def test_spammy_bio_is_flagged():
    flag = score_follower(
        _follower(
            username="promo_blast",
            description="FREE crypto giveaway!!! DM me on telegram for signals",
            tweet_count=3,
        ),
        CleanupConfig(),
    )
    assert flag is not None
    assert any("bio" in reason.lower() or "spam" in reason.lower() for reason in flag.reasons)
    assert flag.automatic is False


def test_multiple_spam_signals_suggest_block():
    flag = score_follower(
        _follower(
            username="x7k2p9q1",
            name="x7k2p9q1",
            description="Claim your airdrop now. WhatsApp +000",
            default_profile_image=True,
            tweet_count=0,
            followers_count=2,
            following_count=1800,
            created_at="2026-12-01T00:00:00.000Z",
        ),
        CleanupConfig(),
    )
    assert flag is not None
    assert flag.suggestion == "block"
    assert flag.automatic is False


def test_audit_followers_never_marks_automatic_and_skips_self():
    followers = [
        _follower(id="9999", username="my_own_alt"),
        _follower(
            id="2002",
            username="egg_bot",
            default_profile_image=True,
            tweet_count=0,
            description="",
        ),
        _follower(),
    ]
    flags = audit_followers(followers, self_ids={"9999"}, config=CleanupConfig())
    assert all(flag.automatic is False for flag in flags)
    assert {flag.account_id for flag in flags} == {"2002"}
