---
name: keep-cache-warm
description: Keeps a thread's prompt cache alive while it waits on a long background job. Checks how long the provider's cache lasts, then wakes the thread just before it expires for a one-word reply. Use before waiting on a job that may outlast the cache, such as model training, a long build, a large test suite or a data export. In Claude Code, use it on main threads only, where a subscription gets a 1-hour cache. Measured on a month of real Claude Code sessions, it would make returning from a long job about 13x cheaper, an estimated saving of 93%.
---

# Keep the cache warm

When the cache expires, the next request pays to process the whole conversation again. Reading the cache costs a small fraction of that, and with most providers it also restarts the expiry timer.

## 1. Check how long your cache lasts

Find the lifetime for the provider, model and account you are running on now. Don't assume one hour.

| Where you run | Cache lifetime |
|---|---|
| Claude Code main thread, on a subscription within its usage limit | 1 hour |
| Claude Code main thread, on an API key, a cloud provider or usage credits past the limit | 5 minutes |
| Claude Code subagent | 5 minutes, so don't use this skill there |
| Any other provider | Look it up in the provider's prompt caching docs |

In Claude Code, `promptCacheTtl`, `CLAUDE_CODE_PROMPT_CACHE_TTL`, `ENABLE_PROMPT_CACHING_1H` and `FORCE_PROMPT_CACHING_5M` can change this. To confirm, look at `usage.cache_creation` for the latest main-thread requests in the session log: one-hour writes are counted in `ephemeral_1h_input_tokens`, five-minute writes in `ephemeral_5m_input_tokens`.

For another provider, also check that reading the cache restarts the timer, and what a cache write and a cache read cost.

Don't use this skill if you can't find the lifetime, if a read doesn't restart the timer, or if the job will end before the cache expires.

## 2. Set the timer

- **Timer length:** five sixths of the lifetime, rounded down to a whole minute. That is 50 minutes for a 1-hour cache and 4 minutes for a 5-minute cache.
- **Longest wait worth covering:** the cost of processing the conversation again divided by the cost of one cache read, times the timer length. Stop there or at 24 hours, whichever comes first. On Claude Opus 5.6 that is 24 hours with the 1-hour cache and about 100 minutes with the 5-minute cache.

If the job will clearly run longer than that, don't start.

## 3. Wait

1. Start the job in the background as usual.
2. Start the timer in the same thread, as a background command that wakes you when it ends. In Claude Code, run `sleep 3000` for 50 minutes with the Bash tool, `run_in_background: true` and `timeout: 3600000`. The default background timeout is 30 minutes, which would stop that timer early.
3. If your app needs to be told about background tasks you are waiting on, name both the job and the timer.
4. End your turn.

When the timer fires:

- **The job is still running:** start the same timer again and reply with one word. Don't read logs or check progress, because that adds tokens to the conversation.
- **The job has ended:** don't start another timer.

When the job ends, stop the timer if it is still running, then carry on with the work.

Stop early if a request shows almost no tokens read from the cache, because the cache is already gone.

## Don't use it

- While waiting for a person, because nobody knows how long that will take.
- From a new thread or a subagent to keep another thread warm, because each has its own cache.
