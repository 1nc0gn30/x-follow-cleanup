# Daily slow unfollow prompt

Paste this into Grok Bot only after you have reviewed and approved a queue.

```
Use the x-follow-cleanup skill.

Run today's slow unfollow batch. Review-first rules still apply.

1. Read data/queue.json and data/done.jsonl.
2. Plan a batch with the CLI. Default cap is 15 unfollows. Skip anyone already in the done log, anyone on my allowlist, and my own accounts.
3. Show me today's planned batch and wait if I have not approved those ids.
4. Unfollow only approved accounts, one at a time, waiting several minutes between each.
5. Stop immediately on HTTP 429, a lock, or a spam warning. Do not continue the batch.
6. Append each result to data/done.jsonl.
7. Tell me who was unfollowed, who was skipped, and whether we stopped early.

Do not touch follower removals or blocks unless I name those accounts.
```
