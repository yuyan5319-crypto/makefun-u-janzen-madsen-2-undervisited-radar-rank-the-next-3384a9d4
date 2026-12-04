#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot {"snapshot_date": ..., "games": [...]} and writes
{"ranked": [...]} with at most 10 eligible game ids (visits < 25,000),
likeliest breakout first.

How it works (fitted on the 12 public practice snapshots):
  * One-day spikes that fade are the big trap, so any day jumping >3x over
    the median of the previous 6 days is replaced by that baseline when the
    days after it decay (or it is the last day, or the previous day was
    already a spike). A sustained step-up is kept as real growth.
  * Each remaining game gets a growth velocity: recent daily level times the
    log-linear slope of its daily visits, capped, and boosted by retention
    signals (favorites/visits ratio and average session length).
  * Very new games (2-4 days of history) are scored the same way from their
    short series and appended after the established growers; 1-day games
    carry no usable trend and are skipped.
  * If the whole platform is drifting down (total daily visits of all games
    in the second half of the window vs the first half below 1.075), the
    week looks like a no-breakout week and the answer is an empty list,
    which is the only way to score on such weeks.

Pure standard library, deterministic, no network. Runs in well under a
second on a 340-game snapshot. Each game is scored in isolation, so one
malformed record can never wipe out the whole answer.
"""

import json
import math
import os
import sys

ELIGIBLE_MAX = 25000        # games with fewer visits may be picked
MAX_PICKS = 10
GROWER_THRESHOLD = 80.0     # minimum velocity for an established grower
LAUNCH_THRESHOLD = 160.0    # minimum velocity for a 2-4 day launch
SLOPE_CAP = 0.30            # cap on the fitted daily log-growth rate
LAUNCH_SLOPE_CAP = 0.20
DRIFT_GATE = 1.075          # platform drift below this -> empty list


def median(values):
    xs = sorted(values)
    n = len(xs)
    if n == 0:
        return 0.0
    if n % 2:
        return float(xs[n // 2])
    return (xs[n // 2 - 1] + xs[n // 2]) / 2.0


def despike(daily):
    """Replace one-day spike days (and their decay tail) with the baseline.

    A day is a spike when it jumps to more than 3x the median of the
    previous six days and the days after it fall back (median of the next
    three days under 85% of it), or the previous day was already a spike,
    or it is the last day with no follow-up to judge by. A jump that
    stays up is real growth and is kept.
    """
    out = list(daily)
    flagged = [False] * len(daily)
    for i, value in enumerate(daily):
        prev = [x for x in daily[max(0, i - 6):i] if x > 0]
        base = median(prev) if prev else 0.0
        if base > 0 and value > 3 * base:
            nxt = [x for x in daily[i + 1:i + 4] if x > 0]
            nxt_med = median(nxt) if nxt else None
            if (i > 0 and flagged[i - 1]) or nxt_med is None or nxt_med < 0.85 * value:
                flagged[i] = True
                out[i] = base
    return out


def log_slope(points):
    """Least-squares slope of log(value) against day index."""
    if len(points) < 2:
        return 0.0
    n = len(points)
    mx = sum(p[0] for p in points) / n
    my = sum(p[1] for p in points) / n
    den = sum((p[0] - mx) ** 2 for p in points)
    if den == 0:
        return 0.0
    return sum((p[0] - mx) * (p[1] - my) for p in points) / den


def platform_drift(games):
    """Total daily visits, second half of the window vs first half.

    Only games with a usable numeric daily series count, so one malformed
    record cannot corrupt the week-level signal.
    """
    series = []
    for g in games:
        dv = g.get("daily_visits")
        if (isinstance(dv, list) and len(dv) >= 2
                and all(isinstance(v, (int, float)) for v in dv)):
            series.append(dv)
    if not series:
        return 1.0
    n = min(len(dv) for dv in series)
    if n < 2:
        return 1.0
    totals = [0] * n
    for dv in series:
        for d in range(n):
            totals[d] += dv[d]
    half = n // 2
    first = sum(totals[:half])
    second = sum(totals[half:])
    if first <= 0:
        return 1.0
    return second / first


def score_game(g):
    """Velocity score for one eligible game, or None to skip it.

    Returns (kind, velocity, game id) with kind 0 for an established
    grower and 1 for a 2-4 day launch.
    """
    visits = g.get("visits")
    daily = g.get("daily_visits")
    gid = g.get("id")
    if not isinstance(gid, str) or not gid:
        return None
    if not isinstance(visits, (int, float)) or visits >= ELIGIBLE_MAX:
        return None
    if not daily or not isinstance(daily, list):
        return None
    daily = [v for v in daily if isinstance(v, (int, float))]
    nonzero = sum(1 for v in daily if v > 0)
    if nonzero <= 1:
        return None  # a single day of history carries no trend signal

    clean = despike(daily)
    favr = (g.get("favorites") or 0) / visits if visits > 0 else 0.0
    sess = g.get("avg_session_min") or 0.0
    retention = (0.7 + 3.0 * favr) * (0.8 + 0.5 * sess / 40.0)

    if nonzero <= 4:
        # New launch: slope over its few days of history, level is the
        # mean of its nonzero days.
        points = [(i, math.log(v)) for i, v in enumerate(clean) if v > 0]
        slope = log_slope(points)
        nz_vals = [v for v in clean if v > 0]
        level = sum(nz_vals) / len(nz_vals) if nz_vals else 0.0
        velocity = level * min(max(slope, 0.0), LAUNCH_SLOPE_CAP) * retention
        return (1, velocity, gid)

    level = sum(clean[-3:]) / 3.0
    if level <= 0:
        return None
    points = [(i, math.log(v)) for i, v in enumerate(clean) if v > 0][-10:]
    slope = log_slope(points)
    velocity = level * min(max(slope, 0.0), SLOPE_CAP) * retention
    return (0, velocity, gid)


def rank(snapshot):
    games = snapshot.get("games") or []
    if not games:
        return []

    # A weak platform week means (in practice) nothing breaks out: the
    # only scoring answer is the empty list.
    if platform_drift(games) < DRIFT_GATE:
        return []

    growers = []   # (velocity, game id)
    launches = []  # (velocity, game id), appended after the growers
    for g in games:
        if not isinstance(g, dict):
            continue
        try:
            scored = score_game(g)
        except Exception:
            continue  # one bad record must not sink the whole answer
        if scored is None:
            continue
        kind, velocity, gid = scored
        if kind == 0:
            growers.append((velocity, gid))
        else:
            launches.append((velocity, gid))

    growers.sort(key=lambda t: -t[0])
    launches.sort(key=lambda t: -t[0])
    picks = [gid for v, gid in growers if v >= GROWER_THRESHOLD][:MAX_PICKS]
    room = MAX_PICKS - len(picks)
    if room > 0:
        picks += [gid for v, gid in launches if v >= LAUNCH_THRESHOLD][:room]
    return picks


def find_case():
    """Locate the input snapshot and the output path.

    Priority: argv paths, then a single *.in file under /input, then stdin.
    Returns (text, output_path_or_None).
    """
    if len(sys.argv) >= 2:
        with open(sys.argv[1], "r", encoding="utf-8") as fh:
            text = fh.read()
        out = sys.argv[2] if len(sys.argv) >= 3 else None
        if out is None and "/input/" in sys.argv[1]:
            name = os.path.basename(sys.argv[1])
            stem = name[:-3] if name.endswith(".in") else name
            out = "/output/" + stem + ".out"
        return text, out
    if os.path.isdir("/input"):
        names = sorted(fn for fn in os.listdir("/input") if fn.endswith(".in"))
        if names:
            path = "/input/" + names[0]
            with open(path, "r", encoding="utf-8") as fh:
                text = fh.read()
            stem = names[0][:-3]
            return text, "/output/" + stem + ".out"
    return sys.stdin.read(), None


def main():
    text, out_path = find_case()
    try:
        snapshot = json.loads(text)
    except Exception:
        snapshot = {}
    try:
        picks = rank(snapshot if isinstance(snapshot, dict) else {})
    except Exception:
        picks = []
    answer = json.dumps({"ranked": picks})
    if out_path:
        try:
            os.makedirs(os.path.dirname(out_path), exist_ok=True)
        except Exception:
            pass
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(answer + "\n")
    else:
        sys.stdout.write(answer + "\n")


if __name__ == "__main__":
    main()
