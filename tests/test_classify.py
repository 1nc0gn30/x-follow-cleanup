"""Classification is based on reciprocity, not raw engagement volume."""

from x_follow_cleanup.classify import classify_following, classify_one
from x_follow_cleanup.config import CleanupConfig
from x_follow_cleanup.models import Account, EngagementSignals


def _account(**kwargs) -> Account:
    defaults = {
        "id": "1001",
        "username": "quiet_reader",
        "name": "Quiet Reader",
        "follows_you": False,
        "you_follow": True,
        "is_company": False,
        "is_hiring_target": False,
        "in_group_chat": False,
    }
    defaults.update(kwargs)
    return Account(**defaults)


def _signals(**kwargs) -> EngagementSignals:
    defaults = {
        "account_id": "1001",
        "likes_on_your_posts": 0,
        "replies_on_your_posts": 0,
        "reposts_of_your_posts": 0,
        "quotes_of_your_posts": 0,
        "unprompted_mentions": 0,
        "unprompted_replies": 0,
        "prompted_replies": 0,
        "dms_from_them": 0,
        "signals_complete": True,
    }
    defaults.update(kwargs)
    return EngagementSignals(**defaults)


def test_allowlist_is_keep_protected_even_with_zero_engagement():
    result = classify_one(
        _account(username="trusted_peer"),
        _signals(),
        allowlist={"trusted_peer"},
        self_ids={"9999"},
        config=CleanupConfig(),
    )
    assert result.category == "KEEP_PROTECTED"
    assert "allowlist" in result.reason.lower()


def test_own_account_is_never_a_candidate():
    result = classify_one(
        _account(id="9999", username="my_own_alt"),
        _signals(account_id="9999"),
        allowlist=set(),
        self_ids={"9999"},
        config=CleanupConfig(),
    )
    assert result.category == "KEEP_PROTECTED"
    assert "own" in result.reason.lower()


def test_any_unprompted_like_is_keep_engaged():
    result = classify_one(
        _account(),
        _signals(likes_on_your_posts=1),
        allowlist=set(),
        self_ids=set(),
        config=CleanupConfig(),
    )
    assert result.category == "KEEP_ENGAGED"


def test_dm_counts_as_reciprocity():
    result = classify_one(
        _account(),
        _signals(dms_from_them=1),
        allowlist=set(),
        self_ids=set(),
        config=CleanupConfig(),
    )
    assert result.category == "KEEP_ENGAGED"
    assert "dm" in result.reason.lower()


def test_unprompted_mention_or_reply_is_keep_engaged():
    mention = classify_one(
        _account(),
        _signals(unprompted_mentions=1),
        allowlist=set(),
        self_ids=set(),
        config=CleanupConfig(),
    )
    reply = classify_one(
        _account(id="1002", username="replier"),
        _signals(account_id="1002", unprompted_replies=1),
        allowlist=set(),
        self_ids=set(),
        config=CleanupConfig(),
    )
    assert mention.category == "KEEP_ENGAGED"
    assert reply.category == "KEEP_ENGAGED"


def test_repost_and_quote_count_as_reciprocity():
    repost = classify_one(
        _account(),
        _signals(reposts_of_your_posts=1),
        allowlist=set(),
        self_ids=set(),
        config=CleanupConfig(),
    )
    quote = classify_one(
        _account(id="1003", username="quoter"),
        _signals(account_id="1003", quotes_of_your_posts=1),
        allowlist=set(),
        self_ids=set(),
        config=CleanupConfig(),
    )
    assert repost.category == "KEEP_ENGAGED"
    assert quote.category == "KEEP_ENGAGED"


def test_one_sided_never_engaged_is_candidate_with_reason():
    result = classify_one(
        _account(follows_you=False),
        _signals(),
        allowlist=set(),
        self_ids=set(),
        config=CleanupConfig(),
    )
    assert result.category == "CANDIDATE"
    assert result.reason
    assert "never" in result.reason.lower() or "one-sided" in result.reason.lower()


def test_prompted_only_replies_are_not_reciprocity():
    result = classify_one(
        _account(),
        _signals(prompted_replies=4, replies_on_your_posts=4),
        allowlist=set(),
        self_ids=set(),
        config=CleanupConfig(),
    )
    assert result.category == "USER_DECIDES"
    assert "prompt" in result.reason.lower() or "tag" in result.reason.lower()


def test_company_without_engagement_is_user_decides():
    result = classify_one(
        _account(username="acme_hiring", is_company=True),
        _signals(),
        allowlist=set(),
        self_ids=set(),
        config=CleanupConfig(),
    )
    assert result.category == "USER_DECIDES"
    assert "company" in result.reason.lower() or "hiring" in result.reason.lower()


def test_hiring_target_without_engagement_is_user_decides():
    result = classify_one(
        _account(username="recruiter_lee", is_hiring_target=True),
        _signals(),
        allowlist=set(),
        self_ids=set(),
        config=CleanupConfig(),
    )
    assert result.category == "USER_DECIDES"


def test_group_chat_member_with_no_public_engagement_is_user_decides():
    result = classify_one(
        _account(in_group_chat=True),
        _signals(),
        allowlist=set(),
        self_ids=set(),
        config=CleanupConfig(),
    )
    assert result.category == "USER_DECIDES"
    assert "group" in result.reason.lower()


def test_incomplete_signals_are_user_decides_when_in_doubt_keep():
    result = classify_one(
        _account(),
        _signals(signals_complete=False),
        allowlist=set(),
        self_ids=set(),
        config=CleanupConfig(),
    )
    assert result.category == "USER_DECIDES"
    assert "incomplete" in result.reason.lower() or "doubt" in result.reason.lower()


def test_missing_signals_are_user_decides():
    result = classify_one(
        _account(),
        None,
        allowlist=set(),
        self_ids=set(),
        config=CleanupConfig(),
    )
    assert result.category == "USER_DECIDES"


def test_mutual_follow_without_engagement_defaults_to_user_decides():
    result = classify_one(
        _account(follows_you=True),
        _signals(),
        allowlist=set(),
        self_ids=set(),
        config=CleanupConfig(),
    )
    assert result.category == "USER_DECIDES"
    assert "follow" in result.reason.lower()


def test_threshold_requires_configured_minimum_engagements():
    config = CleanupConfig(min_unprompted_engagements=2)
    one_like = classify_one(
        _account(),
        _signals(likes_on_your_posts=1),
        allowlist=set(),
        self_ids=set(),
        config=config,
    )
    two_likes = classify_one(
        _account(),
        _signals(likes_on_your_posts=2),
        allowlist=set(),
        self_ids=set(),
        config=config,
    )
    assert one_like.category == "USER_DECIDES"
    assert two_likes.category == "KEEP_ENGAGED"


def test_classify_following_skips_accounts_you_do_not_follow():
    following = [_account(id="1", username="kept_follow", you_follow=True)]
    extra = _account(id="2", username="not_followed", you_follow=False)
    results = classify_following(
        following + [extra],
        signals_by_id={"1": _signals(account_id="1", likes_on_your_posts=1)},
        allowlist=set(),
        self_ids=set(),
        config=CleanupConfig(),
    )
    ids = {row.account_id for row in results}
    assert ids == {"1"}
    assert results[0].category == "KEEP_ENGAGED"
