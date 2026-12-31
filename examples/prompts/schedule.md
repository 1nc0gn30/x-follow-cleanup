# Example daily schedule

Use a Grok Bot routine, or any agent scheduler, with two prompts:

| When | Prompt file | Purpose |
| --- | --- | --- |
| Once, then weekly | `examples/prompts/daily-audit.md` | Refresh lists, signals, and the review queue |
| Every day, after you approve | `examples/prompts/daily-batch.md` | Unfollow a small approved batch |

Suggested daily time: a quiet hour when you can glance at the report. Keep the cap at 15 unless you deliberately raise it.

If a day hits a rate limit, skip the rest of that day's batch and resume tomorrow from the done log.
