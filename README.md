# x-follow-cleanup

A small open-source kit for cleaning up who you follow, and who follows you, on X.

The idea is **reciprocity**, not raw numbers. An account is a cleanup candidate when you follow them, but they have never engaged on your posts (likes, comments, reposts, quotes), never mentioned or replied to you unprompted, and never DM'd. Replies that only happen because you tagged or boosted them count as prompted, not as real engagement. When in doubt, the kit keeps the account.

This is a library, CLI, and Grok Bot skill. It is not a website. Nothing is unfollowed until you approve a queue file.

## What you get

- A Grok Bot skill (`SKILL.md`) that tells an agent how to pull lists, collect signals, classify accounts, and run slow daily batches
- A classifier that labels each follow `KEEP_PROTECTED`, `KEEP_ENGAGED`, `CANDIDATE`, or `USER_DECIDES`
- A followers-side audit that **suggests** remove or block for likely spam or bot followers
- Safety defaults: review first, allowlist, daily cap of 15, spacing between unfollows, stop on 429 or lock/spam warnings, append-only done log, never touch your own accounts
- Synthetic sample data (no real handles) and example routine prompts

## Safety defaults

| Default | Behavior |
| --- | --- |
| Review first | The CLI writes `queue.json` with `pending_review`. Unfollows wait for approval. |
| Allowlist | Handles in `allowlist.txt` are always `KEEP_PROTECTED`. |
| Daily cap | 15 unfollows a day, unless you change `daily_unfollow_cap`. |
| Spacing | At least 5 minutes between unfollows. |
| Stop conditions | HTTP 429, account lock, or spam warning ends the run. |
| Done log | `done.jsonl` is append-only so a later day can resume. |
| Own accounts | Your user id and username are never queued. |
| Followers | Spam flags are suggestions only. |

## Setup for non-coders (Grok Bot)

You need:

1. A Grok Bot that can use an X connector
2. This repository on the bot's computer, or a copy of the files
3. Python 3.10 or newer

### 1. Put the kit where the bot can read it

Ask the bot:

```
Clone or open the x-follow-cleanup repository, then install it with:
python3 -m pip install -e .
```

If you already downloaded the folder, tell the bot the folder path instead.

### 2. Give the bot the skill

Copy `SKILL.md` into the bot's skills, or paste this:

```
Read SKILL.md in the x-follow-cleanup repo and follow it whenever I ask to clean up X follows or followers.
```

The skill frontmatter `name` is `x-follow-cleanup`.

### 3. Connect X

Connect the X plugin in Grok Bot and sign in. The bot should use that connection. Do not paste a password or API key into chat.

### 4. Make your private working files

Ask the bot to copy the examples:

```
Copy examples/config.example.json to data/config.json
Copy examples/allowlist.example.txt to data/allowlist.txt
```

Edit `data/allowlist.txt` and add every handle you never want suggested for unfollow: friends, family, collaborators, and anyone you are unsure about. One handle per line. `@` is optional.

`data/` is gitignored so your lists stay off the public repo.

### 5. Run the first audit

Paste the prompt in `examples/prompts/daily-audit.md`, or say:

```
Audit my X follows with x-follow-cleanup. Do not unfollow anyone. Show me the queue.
```

The bot will:

1. Pull following and followers
2. Collect all-time engagement signals
3. Classify each follow
4. Flag likely spam followers as suggestions
5. Write a review queue

### 6. Review the queue yourself

Open `data/queue.json` or read the bot's summary.

- `CANDIDATE` means one-sided and never engaged
- `USER_DECIDES` means borderline: companies, hiring targets, group-chat members, prompted-only replies, mutual follows with no engagement, or incomplete data
- Follower flags are suggestions only

Tell the bot which ids to approve. Example:

```
Approve 1004 and 1010 for unfollow. Keep everyone in USER_DECIDES for now.
```

### 7. Run a slow daily batch

After you approve, paste `examples/prompts/daily-batch.md` or say:

```
Run today's approved unfollow batch. Cap 15. Stop on any rate limit or lock warning.
```

The bot unfollows only approved accounts, waits several minutes between each, records `data/done.jsonl`, and stops if X pushes back.

### 8. Optional daily routine

Use `examples/prompts/schedule.md`:

- Weekly audit to refresh the queue
- Daily batch after you have approved names

## Categories

| Category | Meaning |
| --- | --- |
| `KEEP_PROTECTED` | Allowlist or your own account |
| `KEEP_ENGAGED` | They liked, replied, reposted, quoted, mentioned, or DM'd |
| `CANDIDATE` | One-sided follow with no reciprocity; includes a reason string |
| `USER_DECIDES` | Borderline; you choose |

Default thresholds live in `examples/config.example.json`. You can raise `min_unprompted_engagements`, change the daily cap, or set `mutual_follow_without_engagement` to `candidate` if you want silent mutual follows treated as candidates. The default is `user_decides`, because when in doubt the kit keeps the account.

## CLI (optional)

From the repo root, after `python3 -m pip install -e .`:

```bash
python3 -m x_follow_cleanup classify \
  --following examples/following.sample.json \
  --followers examples/followers.sample.json \
  --signals examples/signals.sample.json \
  --allowlist examples/allowlist.example.txt \
  --config examples/config.example.json \
  --self-id 9000 \
  --self-username sample_self \
  --out /tmp/classified.json

python3 -m x_follow_cleanup audit-followers \
  --followers examples/followers.sample.json \
  --config examples/config.example.json \
  --self-id 9000 \
  --out /tmp/follower-flags.json

python3 -m x_follow_cleanup build-queue \
  --classified /tmp/classified.json \
  --follower-flags /tmp/follower-flags.json \
  --self-id 9000 \
  --out /tmp/queue.json
```

End-to-end sample run on the synthetic data:

```bash
python3 -m x_follow_cleanup sample-run --out-dir examples/sample-output
```

Approve, plan, and record:

```bash
python3 -m x_follow_cleanup approve --queue data/queue.json --ids 1004,1010
python3 -m x_follow_cleanup plan-batch \
  --queue data/queue.json \
  --done-log data/done.jsonl \
  --classified data/classified.json \
  --config data/config.json \
  --self-id YOUR_ID \
  --out data/today-batch.json
python3 -m x_follow_cleanup record --done-log data/done.jsonl --id 1004 --action unfollow --status ok
python3 -m x_follow_cleanup stop-check --http-status 429
```

JSON and CSV inputs are both accepted. CSV following files need at least `id` and `username`. CSV signals need `account_id` or `id`.

## Sample data

Everything under `examples/` is synthetic:

- `following.sample.json` / `followers.sample.json` / `signals.sample.json`
- `allowlist.example.txt`
- `config.example.json`
- `prompts/` for Grok Bot routines

No real person's handle or data is included.

## Tests

```bash
python3 -m pip install -e . pytest
python3 -m pytest tests
```

## What this kit will not do

- Unfollow or block without your approval
- Treat a high follower count as a reason to keep or drop someone
- Count prompted replies as reciprocity
- Auto-remove followers
- Store your X password or tokens

## License

MIT. See `LICENSE`.
