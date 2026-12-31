---
name: x-follow-cleanup
description: Use when auditing or cleaning up who the user follows or who follows them on X, especially one-sided accounts that never engaged, or when running a daily slow unfollow batch with review first.
---

# X follow cleanup

Clean up follows by **reciprocity**, not by raw counts. An account is a cleanup candidate only when the user follows them and they have never engaged on the user's own posts, never mentioned or replied unprompted, and never DM'd. When in doubt, keep the account.

This skill never unfollows, removes, or blocks anyone until the user has approved a queue file. Daily batches stay small. Stop immediately on a rate limit or lock/spam warning.

## When to use

- The user wants a cleaner feed because many follows are one-sided
- The user asks who never liked, replied, shared, mentioned, or DM'd
- The user wants a daily slow unfollow routine
- The user wants likely spam or bot followers flagged for review

Do not use this skill to mass-unfollow, to chase follower counts, or to act on accounts the user has not approved.

## Hard rules

1. **Review first.** Write a queue file. Do not call `unfollow_user`, `users_id_block`, or any follower-removal action until the user approves specific accounts.
2. **Allowlist wins.** Anyone on the protected allowlist is `KEEP_PROTECTED`.
3. **Never touch the user's own accounts**, including alts they name.
4. **When in doubt, keep.** Incomplete signals, prompted-only replies, companies, hiring targets, group-chat members, and mutual follows with no engagement go to `USER_DECIDES`.
5. **Prompted replies are not reciprocity.** A reply that only happens because the user tagged, mentioned, or boosted them does not count as engagement.
6. **Daily cap.** Default 15 unfollows a day, spaced at least 5 minutes apart.
7. **Stop on 429, lock, or spam warning.** Do not retry the same write. Tell the user and resume the next day.
8. **Follower spam flags are suggestions only.** Never auto-remove or auto-block a follower.
9. **Append-only done log.** Record every completed action so a later run can resume.
10. **No secrets in chat.** Use the connected X MCP plugin. Never ask for a password, bearer token, or API key.

## Setup the agent should confirm

1. The X connector is available (`get_users_me`, following, followers, mentions, likes/reposts/quotes, Chat).
2. This repo is on disk. If needed: `python3 -m pip install -e .`
3. The user has copied `examples/config.example.json` to `data/config.json` and `examples/allowlist.example.txt` to `data/allowlist.txt`, then added handles they want kept.
4. Working files live under `data/` and are not committed.

Cache the signed-in user from `get_users_me` as `{me}` (`id` and `username`). Pass both as `--self-id` and `--self-username`.

## One-time audit

### 1. Pull following and followers

Page until `meta.next_token` is absent:

- `get_users_me_following` with `max_results` 1000 and `user.fields=created_at,description,profile_image_url,protected,public_metrics,username,name,verified`
- `get_users_me_followers` with the same fields

Write:

- `data/following.json` — list of `{id, username, name, is_company, is_hiring_target, in_group_chat}`
- `data/followers.json` — list of follower profiles, including `description`, `profile_image_url`, `default_profile_image`, and `public_metrics`

Mark `is_company`, `is_hiring_target`, and `in_group_chat` only when the user or the profile makes that clear. If unsure, leave them false; the classifier will still keep incomplete cases for review.

### 2. Collect all-time reciprocity signals

For each account the user follows, collect signals **about the user's own posts and inbox**, not about how popular the other account is.

Use these reads, paging fully:

| Signal | How to collect |
| --- | --- |
| Likes on the user's posts | For the user's posts (`get_users_posts` on `{me}`), call `get_posts_liking_users` |
| Reposts of the user's posts | `get_posts_reposted_by` |
| Quotes of the user's posts | `get_posts_quoted_posts` |
| Replies and mentions | `get_users_mentions` on `{me}`, plus replies on the user's posts |
| DMs | `get_chat_conversations` (and message requests only if the user asked to include them). Count inbound messages from that person. Do not decrypt more than needed to see that they wrote. |

Split replies into:

- `unprompted_replies`: they replied or mentioned the user without being tagged, quoted, or boosted by the user first
- `prompted_replies`: they replied only after the user tagged, mentioned, quoted, or boosted them

If a full scan would blow rate limits, scan as far as you can, set `signals_complete` to `false` for accounts you could not finish, and let the classifier mark those `USER_DECIDES`.

Write `data/signals.json` keyed by account id.

### 3. Classify and write outputs

```bash
python3 -m x_follow_cleanup classify \
  --following data/following.json \
  --followers data/followers.json \
  --signals data/signals.json \
  --allowlist data/allowlist.txt \
  --config data/config.json \
  --self-id "$ME_ID" \
  --self-username "$ME_USERNAME" \
  --out data/classified.json

python3 -m x_follow_cleanup audit-followers \
  --followers data/followers.json \
  --config data/config.json \
  --self-id "$ME_ID" \
  --self-username "$ME_USERNAME" \
  --out data/follower-flags.json

python3 -m x_follow_cleanup build-queue \
  --classified data/classified.json \
  --follower-flags data/follower-flags.json \
  --self-id "$ME_ID" \
  --out data/queue.json
```

Show the user four groups:

- `KEEP_PROTECTED` — allowlist and own accounts
- `KEEP_ENGAGED` — any real reciprocity
- `CANDIDATE` — one-sided, never engaged; reason string included
- `USER_DECIDES` — borderline; user must choose

Also show follower flags as **suggestions** (`remove` or `block`), never as actions already taken.

### 4. Wait for approval

Ask the user which queue ids to approve or keep. Then:

```bash
python3 -m x_follow_cleanup approve --queue data/queue.json --ids 1004,1010
python3 -m x_follow_cleanup approve --queue data/queue.json --ids 1006 --reject
```

`USER_DECIDES` rows stay in the queue as `review`. Do not unfollow them unless the user explicitly approves that id **and** you change the action only after they confirm they want an unfollow. Default is to leave them followed.

## Daily slow batch

Run only after a reviewed queue exists.

```bash
python3 -m x_follow_cleanup plan-batch \
  --queue data/queue.json \
  --done-log data/done.jsonl \
  --classified data/classified.json \
  --config data/config.json \
  --self-id "$ME_ID" \
  --out data/today-batch.json
```

If the plan is empty, stop and tell the user why (nothing approved, or daily cap reached).

For each item in `data/today-batch.json`:

1. Confirm the account is still approved, not on the allowlist, and not `{me}`.
2. Call `unfollow_user` with `source_user_id={me}` and `target_user_id` set to that account. Unfollow only accounts the user approved.
3. If the tool returns 429, a lock, or a spam warning, run `python3 -m x_follow_cleanup stop-check --http-status 429` (or pass the warning text). On `STOP`, record the failure, do not continue the batch, and tell the user.
4. On success, append the done log:

```bash
python3 -m x_follow_cleanup record \
  --done-log data/done.jsonl \
  --id ACCOUNT_ID \
  --username HANDLE \
  --action unfollow \
  --status ok
```

5. Wait the planned spacing (default 5 minutes) before the next unfollow.

Do not unfollow more than the daily cap. Do not batch-call unfollows in a tight loop.

Follower suggestions are a separate, slower review. Remove or block a follower only after the user names that account. Blocking is stronger than unfollowing; confirm twice.

## Resume

If a run stops, the next day:

1. Read `data/done.jsonl` and skip those ids
2. Re-plan from the same approved queue
3. Do not re-audit from scratch unless the user asks

## What to report back

- Counts in each category
- The candidate list with reason strings
- The `USER_DECIDES` list, with why each is borderline
- Follower suggestions, labeled as suggestions
- Today's planned batch, or that you are waiting for approval
- Any stop condition

Never claim you unfollowed someone unless the write succeeded and the done log was updated.
