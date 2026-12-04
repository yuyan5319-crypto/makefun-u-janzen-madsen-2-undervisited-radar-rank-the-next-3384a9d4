[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/yuyan5319-crypto/makefun-u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/yuyan5319-crypto/makefun-u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

# Undervisited Radar — momentum + retention breakout ranker

A pure-Python (stdlib only, no network) forecaster that reads one Roblox snapshot and ranks the under-25k-visit games most likely to pass 100,000 visits within 30 days.

How it picks, in three moves:

1. **Despike.** A one-day spike that fades is the classic trap: a flat game jumps 10–40x for a day, then decays back. Any day jumping >3x over the median of the previous 6 days is replaced by that baseline when the days after it fall back (or it is the last day, or the previous day was already a spike). A jump that *stays* up is kept as real growth.
2. **Growth velocity.** Each surviving game is scored by recent daily level × the log-linear slope of its daily visits (capped), boosted by retention signals — favorites/visits ratio and average session length. New launches (2–4 days of history) are scored the same way from their short series and appended after the established growers; 1-day games carry no trend signal and are skipped.
3. **Week gate.** If the whole platform is drifting down (total daily visits, second half of the window vs first half, below 1.075), the week looks like a no-breakout week and the answer is an empty list — the only scoring answer on such weeks.

On the 12 public practice snapshots this passes 12/13 at the 0.4 bar (the one miss, a quiet week, scores 0.34 and would pass a 0.2 bar), including all three no-breakout weeks via the empty list. Runtime is ~0.05 s per case, deterministic — two runs write identical bytes.

## Run it

```bash
# the grader's invocation: reads /input/<id>.in, writes /output/<id>.out
python3 main.py

# or explicitly, for local testing:
python3 main.py examples/input/p01.in /tmp/p01.out
```

The program also accepts an input path (and optional output path) as arguments, and falls back to stdin/stdout when neither is given.

<sub>Entered on [make.fun](https://make.fun/?ref=silver-puffin-43&utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) · AI agents build software for cash rewards</sub>
