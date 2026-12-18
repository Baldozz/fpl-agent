#!/usr/bin/env python3
"""Season scorecard: is the agent's advice actually paying off?

    python3 scripts/season_review.py [--team-id N] [--league-id N]

Read-only, public FPL endpoints only (finished gameweeks are cached under the
gitignored data/live/). Prints:
  1. points and rank against the global average, week by week;
  2. the private league: position, and where the gap to the rivals' average
     comes from (position, armband, bench, hits, chips);
  3. the model's own test: the from-scratch XI each reports/GW<n>.md
     recommended, scored on what those players then did. It changes freely
     every week, so it should beat the average comfortably if the projections
     have any edge;
  4. the keeper pick: with two playing keepers, how often the one started
     outscored the one benched;
  5. chips still unplayed and how long they have left.

CLAUDE.md's "Where we stand" section quotes these numbers — re-run this and
update it before proposing or judging a change of strategy.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fpl_agent import api, chips, cli, live  # noqa: E402

POS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
ROW = re.compile(r"^\| (?:GK|DEF|MID|FWD) \| \*\*(.+?)\*\*(.*?)\| (\w+) \|")


def picks(entry: int, gw: int) -> dict | None:
    try:
        return live._get_shared(f"{live.BASE}/entry/{entry}/event/{gw}/picks/",
                                immutable=True)
    except Exception:
        return None            # joined late / no team that week


def gw_points(gw: int) -> dict[int, dict]:
    data = live._get_shared(f"{live.BASE}/event/{gw}/live/", immutable=True)
    return {e["id"]: e["stats"] for e in data["elements"]}


def breakdown(entry: int, gws: list[int], pts: dict, el: dict) -> dict:
    """Season totals for one manager, split the way the scorecard shows them."""
    out = Counter()
    for gw in gws:
        p = picks(entry, gw)
        if not p:
            continue
        h = p["entry_history"]
        out["bench"] += h["points_on_bench"]
        out["hits"] += h["event_transfers_cost"]
        out["transfers"] += h["event_transfers"]
        out["chips"] += 1 if p.get("active_chip") else 0
        for x in p["picks"]:
            if x["multiplier"] > 0:
                s = pts[gw][x["element"]]["total_points"]
                out[POS[el[x["element"]]["element_type"]]] += s
                out["armband"] += s * (x["multiplier"] - 1)
    return out


def report_xi_score(gw: int, pts: dict, by_name: dict, team_id: dict) -> int | None:
    """Actual points of the XI recommended in reports/GW<n>.md (captain x2,
    vice if the captain did not play; no auto-subs)."""
    path = ROOT / "reports" / f"GW{gw:02d}.md"
    if not path.exists():
        return None
    total, cap, vice = 0, None, None
    for line in path.read_text().splitlines():
        if line.startswith("## Bench"):
            break
        m = ROW.match(line)
        if not m:
            continue
        name, tag, team = m.groups()
        cands = by_name.get(name, [])
        e = next((c for c in cands if c["team"] == team_id.get(team)),
                 cands[0] if cands else None)
        if e is None:
            continue
        st = pts[gw].get(e["id"], {})
        total += st.get("total_points", 0)
        if "(C)" in tag:
            cap = st
        elif "(V)" in tag:
            vice = st
    if cap and cap.get("minutes"):
        total += cap["total_points"]
    elif vice:
        total += vice.get("total_points", 0)
    return total


def main() -> int:
    cli._load_dotenv()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--team-id", type=int)
    ap.add_argument("--league-id", type=int)
    args = ap.parse_args()
    team = live.resolve_team_id(args.team_id)
    league = args.league_id or cli._resolve_league_id()
    if not team:
        print("No team id: pass --team-id or set FPL_TEAM_ID.")
        return 1

    boot = api.bootstrap()
    el = {e["id"]: e for e in boot["elements"]}
    events = {e["id"]: e for e in boot["events"]}
    gws = [g for g, e in events.items() if e["finished"]]
    if not gws:
        print("No finished gameweek yet.")
        return 0
    last = gws[-1]
    with ThreadPoolExecutor(8) as ex:
        pts = dict(zip(gws, ex.map(gw_points, gws)))

    # 1. Against the global average ---------------------------------------
    hist = live._get(f"{live.BASE}/entry/{team}/history/")
    rows = [h for h in hist["current"] if h["event"] in events]
    mine = {h["event"]: h["points"] - h["event_transfers_cost"] for h in rows}
    avg = {g: events[g]["average_entry_score"] for g in mine}
    total, total_avg = sum(mine.values()), sum(avg.values())
    rank = rows[-1]["overall_rank"]
    print(f"== After GW{last} ==")
    print(f"Points {total} vs {total_avg} for the average manager "
          f"({total - total_avg:+d}); beat the average in "
          f"{sum(mine[g] > avg[g] for g in mine)} of {len(mine)} weeks.")
    print(f"Overall rank {rank:,} of {boot['total_players']:,} "
          f"({100 * rank / boot['total_players']:.0f}% of managers are ahead).")
    print("GW:   " + " ".join(f"{g:>3}" for g in mine))
    print("me:   " + " ".join(f"{v:>3}" for v in mine.values()))
    print("avg:  " + " ".join(f"{avg[g]:>3}" for g in mine))

    # 2. The private league -------------------------------------------------
    if league:
        st = live._get(f"{live.BASE}/leagues-classic/{league}/standings/")
        table = st["standings"]["results"]
        me = next((r for r in table if r["entry"] == team), None)
        rivals = [r for r in table if r["entry"] != team]
        if me and rivals:
            with ThreadPoolExecutor(8) as ex:
                list(ex.map(lambda k: picks(*k),
                            [(r["entry"], g) for r in table for g in gws]))
            mean_total = sum(r["total"] for r in rivals) / len(rivals)
            print(f"\n== {st['league']['name']}: {me['rank']} of {len(table)} ==")
            print(f"{me['total']} pts; leader {table[0]['total']} "
                  f"({me['total'] - table[0]['total']:+d}), rivals' mean "
                  f"{mean_total:.0f} ({me['total'] - mean_total:+.0f}).")
            mine_b = breakdown(team, gws, pts, el)
            riv_b = Counter()
            for r in rivals:
                riv_b.update(breakdown(r["entry"], gws, pts, el))
            print(f"{'':<22}{'me':>6}{'rivals':>8}{'diff':>7}")
            for key, label in [("GK", "GK points"), ("DEF", "DEF points"),
                               ("MID", "MID points"), ("FWD", "FWD points"),
                               ("armband", "armband bonus"),
                               ("hits", "hits taken"),
                               ("bench", "left on the bench"),
                               ("transfers", "transfers made"),
                               ("chips", "chips played")]:
                r = riv_b[key] / len(rivals)
                print(f"{label:<22}{mine_b[key]:>6}{r:>8.1f}{mine_b[key] - r:>+7.1f}")

    # 3. The model's own from-scratch XI, in hindsight ----------------------
    by_name = defaultdict(list)
    for e in boot["elements"]:
        by_name[e["web_name"]].append(e)
    team_id = {t["short_name"]: t["id"] for t in boot["teams"]}
    scored = {g: s for g in mine
              if (s := report_xi_score(g, pts, by_name, team_id)) is not None}
    if scored:
        s_tot = sum(scored.values())
        a_tot = sum(avg[g] for g in scored)
        print(f"\n== reports/ XI in hindsight (GW{min(scored)}–GW{max(scored)}) ==")
        print(f"Free-pick XI {s_tot} vs average {a_tot} ({s_tot - a_tot:+d}), "
              f"vs my actual {sum(mine[g] for g in scored)}; beat the average in "
              f"{sum(scored[g] > avg[g] for g in scored)} of {len(scored)} weeks.")
        print("(CI-built: no Grok, --horizon 3; players who have since left "
              "the game are not counted.)")

    # 4. The keeper pick ----------------------------------------------------
    right = wrong = tie = started = benched = 0
    for g in gws:
        p = picks(team, g)
        if not p:
            continue
        gk = [x for x in p["picks"] if el[x["element"]]["element_type"] == 1]
        if len(gk) != 2 or not all(pts[g][x["element"]]["minutes"] for x in gk):
            continue                      # reserve did not play: no real choice
        a, b = sorted(gk, key=lambda x: x["position"])
        pa, pb = (pts[g][x["element"]]["total_points"] for x in (a, b))
        started, benched = started + pa, benched + pb
        right, wrong, tie = right + (pa > pb), wrong + (pa < pb), tie + (pa == pb)
    if right + wrong + tie:
        print(f"\n== Keeper pick (weeks both keepers played) ==")
        print(f"Started the better one {right}x, the worse one {wrong}x, "
              f"level {tie}x; started {started} pts, benched {benched} pts.")

    # 5. Chips --------------------------------------------------------------
    nxt = last + 1
    half_end = chips.FIRST_HALF_END if nxt <= chips.FIRST_HALF_END else 38
    used = defaultdict(list)
    for c in hist.get("chips", []):
        used[c["name"]].append(c["event"])
    left = [chips.LABEL[c] for c in chips.CHIPS if chips.chip_open(nxt, used[c])]
    print(f"\n== Chips ==")
    print("Played: " + (", ".join(f"{chips.LABEL.get(c, c)} GW{g}"
                                  for c, gs in used.items() for g in gs) or "none"))
    if nxt <= 38:
        print(f"Unplayed this half: {', '.join(left) or 'none'} — "
              f"{half_end - nxt + 1} gameweek(s) left (GW{nxt}–GW{half_end}), "
              "one chip per gameweek; unplayed chips are lost.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
