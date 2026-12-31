# Daily audit prompt

Paste this into Grok Bot after the X connector is connected and this repo is available.

```
Use the x-follow-cleanup skill.

Run a reciprocity audit of my X follows. Do not unfollow, remove, or block anyone.

1. Identify my account with get_users_me.
2. Pull my full following and followers lists.
3. Collect all-time signals: likes, replies, reposts, and quotes on my posts; unprompted mentions or replies; DMs. Treat replies that only happened because I tagged or boosted someone as prompted, not reciprocity.
4. Classify with the x-follow-cleanup CLI, using my allowlist and config.
5. Flag likely spam or bot followers as suggestions only.
6. Write data/classified.json, data/follower-flags.json, and data/queue.json.
7. Show me KEEP_PROTECTED, KEEP_ENGAGED, CANDIDATE, USER_DECIDES, and follower suggestions.

When in doubt, keep the account. Wait for me to approve queue ids before any change.
```
