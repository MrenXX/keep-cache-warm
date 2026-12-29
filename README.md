# keep-cache-warm

An agent skill that stops long background jobs from making you pay for your whole conversation twice. It is built and measured on Claude Code, and it checks the provider's cache lifetime first, so it can work elsewhere too.

**Estimated saving: returning from a long job gets about 13x cheaper, which is 93% less.** I worked this out from a month of my own Claude Code sessions, by comparing what each expired cache cost with what keep-warm messages would have cost.

## The problem

Claude Code caches the conversation so that each new request doesn't pay full price for the history. On a Claude subscription, that cache lasts one hour for main threads. If an agent starts a 90-minute training run and waits, the cache expires before the agent gets its turn back, so the next request writes the entire conversation to the cache again.

## The fix

Reading the cache restarts its one-hour timer. The skill tells the agent to check how long its cache lasts, then start a slightly shorter background timer next to the job. With a one-hour cache, that is 50 minutes. When the timer fires, the agent starts the next one and replies with one word. That request reads the cache, so the hour starts again.

The timer is shorter than the cache lifetime because the hour counts from the start of the last request, and a message that arrives after the hour saves nothing.

## How long the cache lasts

| Where the agent runs | Cache lifetime | Timer |
|---|---|---|
| Claude Code main thread, on a subscription within its usage limit | 1 hour | 50 minutes |
| Claude Code main thread, on an API key, a cloud provider or usage credits past the limit | 5 minutes by default | 4 minutes |
| Claude Code subagent | 5 minutes by default | Not used |
| Any other provider | The agent looks it up | Five sixths of the lifetime |

The Claude Code rows come from [its prompt caching docs](https://code.claude.com/docs/en/prompt-caching). My own logs agree: over two weeks, 100% of main-thread cache writes used the one-hour cache, and 100% of subagent writes used the five-minute one.

The skill doesn't run if the agent can't find the lifetime, or if reading the cache doesn't restart the timer.

## The numbers

Example: a conversation on Claude Opus 5.6 waits 90 minutes for a job. Take one cache read of the whole conversation as 1x.

| | What happens | Cost |
|---|---|---|
| Cache expired | The whole conversation is written again | 40x |
| Cache kept warm | One keep-warm message, then the agent returns | about 2x |

So the agent's return is about 20x cheaper, whatever the length of the conversation. Longer waits need more keep-warm messages, which is why the average saving is lower than in this example.

Keep-warm messages pay off as long as they cost less together than one rewrite:

| Model, with the one-hour cache | One rewrite costs as much as |
|---|---|
| Opus 5.6 | 40 reads |
| Sonnet 5.6 | 40 reads |
| Fable 5.2 | 80 reads |

These ratios come from December 2026 API prices. At 40 reads the break-even wait is about 32 hours, so the skill stops at 24.

## Measure your own saving

```
python scripts/estimate_savings.py 30 ~/.claude
```

The script reads your local Claude Code logs and prints totals only, never message text. It finds waits of 1 to 24 hours where the cache was lost, then compares what the rewrite cost with what keep-warm messages would have cost. It separates waits that a background job ended from waits for a person, and the 93% covers only the first group.

## Install

```
git clone https://github.com/MrenXX/keep-cache-warm ~/.claude/skills/keep-cache-warm
```

Agents don't always load a skill at the right moment. For a rule that always applies, add this to your `CLAUDE.md`:

> Before you wait on a background job that may outlast your prompt cache, follow the `keep-cache-warm` skill.

## Limits

- The saving is an estimate based on API list prices. On a subscription you save usage limits instead of money.
- The savings were measured only on Claude Code main threads with the one-hour cache. With a five-minute cache on Opus 5.6, keep-warm messages stop paying off after about 100 minutes.
- The savings script supports only Claude Code logs and assumes the one-hour cache.
- It doesn't help while the agent waits for a person, because nobody knows how long that will take.
