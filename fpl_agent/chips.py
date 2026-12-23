"""Chip calendar: when is each chip worth the most?

Values every remaining chip in every gameweek it can still be played, from the
same per-gameweek projections (``Player.gw_proj``) and squad optimiser the
transfer advice uses, so it reacts to YOUR squad rather than the fixture
calendar alone:

  Free Hit       best one-week squad for GW g (your budget, all squad rules)
                 minus your squad's best XI in g — it reverts afterwards, so
                 only that week counts. Blanks/doubles show up on their own.
  Wildcard       best squad for g..g+4, credited with what it gains over your
                 squad in EVERY week from g to a common end (the last scanned
                 week + 4). It is a permanent change, so a later week must pay
                 for the weeks spent with the weaker squad; scoring each week
                 on its own 5-week window made GW19 look as good as GW16.
  Bench Boost    your bench's projected points in g.
  Triple Captain your best MID/FWD captain's projected points in g (the 3rd ×).

All XIs include the captain (MID/FWD, the user's rule) and use the best legal
formation that week. Only one chip may be played per gameweek, so the weeks are
chosen together to maximise the total gained (``_assign``).

An unplayed chip is worth nothing once its half ends. When the scan reaches
that expiry (``ChipPlan.closing``) every week it can still be played has been
valued, so the plan is a decision: each chip gets a week and is never left on
"hold" (``ChipPlan.action``). Before that, a week is only called when it
stands out, because better weeks may lie beyond the scan.

Values assume your current 15 with no other transfers. Advisory only: nothing
here plays a chip.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from itertools import product

from .model import CAPTAIN_POSITIONS, Player, fit_to_buy, pick_captain
from .optimizer import DEFAULT_FORMATION, optimize_ilp

CHIPS = ("freehit", "wildcard", "bboost", "3xc")
LABEL = {"freehit": "Free Hit", "wildcard": "Wildcard",
         "bboost": "Bench Boost", "3xc": "Triple Captain"}
# Gameweeks scanned from the next deadline (clamped to the chip's half).
SCAN_GWS = 8
WILDCARD_WINDOW = 5
# Per-GW projections needed: every scanned week plus a wildcard window after it.
PROJECTION_GWS = SCAN_GWS + WILDCARD_WINDOW - 1
# A week "stands out" when it beats the next-best week by this much (points)
# or this fraction of its value, whichever is larger; otherwise the advice is
# "no clear week yet" — projections this far out don't justify more precision.
CLEAR_MARGIN = 2.0
CLEAR_FRACTION = 0.15
# First-half chips expire at this deadline; warn when this few GWs remain.
FIRST_HALF_END = 19
EXPIRY_WARN_GWS = 4
SOLVE_WORKERS = 4            # parallel optimiser runs per chip
_FORMATIONS = [(d, m, 10 - d - m) for d in range(3, 6) for m in range(2, 6)
               if 1 <= 10 - d - m <= 3]


@dataclass
class FreeHitDraft:
    """The one-week squad behind the Free Hit's value: what to actually pick
    if the chip is played in ``gw``."""
    gw: int
    squad: list[Player]
    xi: list[Player]
    bench: list[Player]
    captain: Player | None
    vice: Player | None
    cost: int                    # tenths spent
    budget: int                  # tenths available (sell value + bank)
    xi_points: float             # the XI's points that week, captain doubled
    current_xi_points: float     # same for the squad you own

    @property
    def gain(self) -> float:
        return self.xi_points - self.current_xi_points


@dataclass
class ChipPlan:
    chip: str
    available: bool
    used: list[int] = field(default_factory=list)
    values: dict[int, float] = field(default_factory=dict)   # gw -> points gained
    best_gw: int | None = None          # this chip's single best week
    runner_up_gw: int | None = None
    planned_gw: int | None = None       # after one-chip-per-week assignment
    clear: bool = False                 # best week stands out from the rest
    expires_gw: int | None = None       # last GW this chip can be played
    rivals_used: int | None = None      # Varsical rivals who played it this half
    rivals_total: int | None = None
    start_gw: int = 0                   # the upcoming GW the scan starts from
    # True when the scan reaches the chip's expiry: every week it can still be
    # played is in ``values``, so the plan is a decision rather than a forecast.
    closing: bool = False
    spare_weeks: int | None = None      # gameweeks left minus chips left (closing)
    # Wildcard only: gain per gameweek if played in a given week, and the last
    # gameweek that gain is counted to (the same for every candidate week).
    weekly: dict[int, dict[int, float]] = field(default_factory=dict)
    credit_end: int | None = None
    # Free Hit only: the squad to pick, built when it is this gameweek's chip.
    draft: FreeHitDraft | None = None

    @property
    def label(self) -> str:
        return LABEL[self.chip]

    @property
    def action(self) -> str | None:
        """What to do with the chip now:
        'play'   play it this gameweek;
        'either' this week or a near-equal later one — a spare week remains;
        'wait'   a later week is planned for it;
        'hold'   no week stands out and its expiry is beyond the scan;
        'lost'   more chips than gameweeks left: no week for this one;
        'active' already activated for the upcoming gameweek.
        None when it isn't available or couldn't be valued."""
        if self.available and self.start_gw in self.used:
            return "active"
        if not self.available or not self.values:
            return None
        if self.planned_gw is None:
            return "lost" if self.closing else "hold"
        if self.planned_gw != self.start_gw:
            return "wait" if (self.clear or self.closing) else "hold"
        if self.clear and self.best_gw == self.start_gw:
            return "play"
        if not self.closing:
            return "hold"
        # Closing, and this is its week. A wildcard only loses by waiting; any
        # other chip can still swap to a near-equal week if one is spare.
        if self.chip == "wildcard" or (self.spare_weeks or 0) <= 0:
            return "play"
        return "either"

    def alt_gw(self, taken: set[int] | frozenset = frozenset()) -> int | None:
        """The best week other than the planned one (and not in ``taken``)."""
        return max((g for g in self.values
                    if g != self.planned_gw and g not in taken),
                   key=self.values.get, default=None)

    @property
    def delay_cost(self) -> float | None:
        """Points lost by playing it one gameweek after the upcoming one."""
        now, nxt = self.values.get(self.start_gw), self.values.get(self.start_gw + 1)
        return None if now is None or nxt is None else now - nxt

    @property
    def best_value(self) -> float:
        return self.values.get(self.best_gw, 0.0) if self.best_gw else 0.0

    @property
    def gws_left(self) -> int | None:
        """Gameweeks left to play it, counting the upcoming one."""
        return None if self.expires_gw is None else self.expires_gw - self.start_gw + 1


def chip_open(upcoming_gw: int, used: list[int]) -> bool:
    """One of each chip per half-season (GW1-19, GW20-38). Open if unused this
    half, or if it's the one activated for the upcoming GW."""
    half = 1 if upcoming_gw <= FIRST_HALF_END else 2
    return all((1 if g <= FIRST_HALF_END else 2) != half or g == upcoming_gw
               for g in used)


def best_xi(squad: list[Player], pts: dict[int, float]) -> tuple[list[Player], float]:
    """Best legal XI for one gameweek's points, any formation, captain doubled
    (MID/FWD only). Returns (xi, points incl. captain)."""
    by_pos = {pos: sorted((p for p in squad if p.pos == pos),
                          key=lambda p: pts.get(p.id, 0.0), reverse=True)
              for pos in (1, 2, 3, 4)}
    best, best_pts = [], -1.0
    for d, m, f in _FORMATIONS:
        if len(by_pos[2]) < d or len(by_pos[3]) < m or len(by_pos[4]) < f \
                or not by_pos[1]:
            continue
        xi = by_pos[1][:1] + by_pos[2][:d] + by_pos[3][:m] + by_pos[4][:f]
        tot = sum(pts.get(p.id, 0.0) for p in xi)
        if tot > best_pts:
            best, best_pts = xi, tot
    return best, best_pts + _captain_pts(best, pts)


def _captain_pts(xi: list[Player], pts: dict[int, float]) -> float:
    pool = [p for p in xi if p.pos in CAPTAIN_POSITIONS] or xi
    return max((pts.get(p.id, 0.0) for p in pool), default=0.0)


def _pts(players: list[Player], gw: int) -> dict[int, float]:
    return {p.id: p.gw_proj.get(gw, 0.0) for p in players}


def _freehit_squad(players, pts, budget, costs) -> list[Player] | None:
    """Best legal 15 for one gameweek's points, then the same "spend what is
    left" second pass as the wildcard draft (the user's rule: no cash left
    idle; it buys pricier starters at ~no projected cost and a playing bench)."""
    from .transfers import _spend_up
    res = optimize_ilp(players, None, None, points=pts, budget=budget,
                       costs=costs)
    if res is None:
        return None
    return _spend_up(players, None, None, pts, budget, costs or {}, *res)[0]


def _value_freehit(current, players, gw, budget, costs=None) -> float | None:
    pts = _pts(players, gw)
    squad = _freehit_squad(players, pts, budget, costs)
    if squad is None:
        return None
    return best_xi(squad, pts)[1] - best_xi(current, pts)[1]


def freehit_draft(current: list[Player], players: list[Player], gw: int,
                  budget: int, costs: dict[int, int] | None = None,
                  upcoming_gw: int | None = None) -> FreeHitDraft | None:
    """The squad ``_value_freehit`` scores: the best legal 15 for ``gw`` alone,
    with its best XI, bench order and armband. For the upcoming gameweek the
    armband follows ``pick_captain`` like the rest of the page; for a later
    one it goes to the best MID/FWD on that week's points. None if the
    optimiser fails."""
    pts = _pts(players, gw)
    squad = _freehit_squad(players, pts, budget, costs)
    if squad is None:
        return None
    xi, total = best_xi(squad, pts)
    ids = {p.id for p in xi}
    rest = [p for p in squad if p.id not in ids]
    bench = ([p for p in rest if p.pos == 1]
             + sorted((p for p in rest if p.pos != 1),
                      key=lambda p: pts.get(p.id, 0.0), reverse=True))
    if gw == upcoming_gw:
        captain, vice = pick_captain(xi)
    else:
        elig = sorted((p for p in xi if p.pos in CAPTAIN_POSITIONS),
                      key=lambda p: pts.get(p.id, 0.0), reverse=True)
        captain, vice = (elig + [None, None])[:2]
    order = {1: 0, 2: 1, 3: 2, 4: 3}
    return FreeHitDraft(
        gw=gw, squad=squad,
        xi=sorted(xi, key=lambda p: (order[p.pos], -pts.get(p.id, 0.0))),
        bench=bench, captain=captain, vice=vice,
        cost=sum((costs or {}).get(p.id, p.cost) for p in squad), budget=budget,
        xi_points=round(total, 1),
        current_xi_points=round(best_xi(current, pts)[1], 1))


def _value_wildcard(current, players, gw, budget, must_include,
                    credit_end, costs=None) -> dict[int, float] | None:
    """Gain per gameweek, gw..credit_end, from playing the wildcard in ``gw``:
    the best squad for gw..gw+WILDCARD_WINDOW-1, compared with the current one
    in every week it would then be in place."""
    credit = list(range(gw, credit_end + 1))
    window = credit[:WILDCARD_WINDOW]
    per_gw = {g: _pts(players, g) for g in credit}
    total = {p.id: sum(per_gw[g][p.id] for g in window) for p in players}
    res = optimize_ilp(players, DEFAULT_FORMATION, must_include, points=total,
                       budget=budget, costs=costs)
    if res is None:
        return None
    return {g: best_xi(res[0], per_gw[g])[1] - best_xi(current, per_gw[g])[1]
            for g in credit}


def _value_bboost(current, gw) -> float:
    pts = _pts(current, gw)
    xi, _ = best_xi(current, pts)
    ids = {p.id for p in xi}
    return sum(pts[p.id] for p in current if p.id not in ids)


def _value_tc(current, gw) -> float:
    pts = _pts(current, gw)
    return _captain_pts(best_xi(current, pts)[0], pts)


def chip_calendar(current: list[Player], players: list[Player], bank: int,
                  upcoming_gw: int, chips_used: dict[str, list[int]],
                  selling: dict[int, int] | None = None,
                  must_include: set[int] | None = None,
                  rival_chips: dict[str, int] | None = None,
                  n_rivals: int | None = None) -> list[ChipPlan]:
    """Per-chip value by gameweek, best week, and a one-chip-per-week plan."""
    selling = selling or {}
    budget = bank + sum(selling.get(p.id, p.cost) for p in current)
    # Owned players are charged at the selling price the budget credits them at.
    costs = {p.id: selling.get(p.id, p.cost) for p in current}
    # Squads built from scratch never buy a flagged player (model.fit_to_buy).
    players = [p for p in players
               if fit_to_buy(p) or p.id in (must_include or set())]
    half_end = FIRST_HALF_END if upcoming_gw <= FIRST_HALF_END else 38
    last = min(upcoming_gw + SCAN_GWS - 1, half_end)
    scan = list(range(upcoming_gw, last + 1))
    horizon_end = max((g for p in current for g in p.gw_proj), default=last)
    # Every wildcard week is credited up to the same gameweek, far enough out
    # that the last scanned week still gets its full window.
    credit_end = max(last, min(horizon_end, last + WILDCARD_WINDOW - 1))

    # A chip already activated for the upcoming gameweek owns that week: FPL
    # allows one chip per gameweek, so no other chip can be played in it.
    active = next((c for c in CHIPS if upcoming_gw in chips_used.get(c, [])), None)

    plans: list[ChipPlan] = []
    for chip in CHIPS:
        used = sorted(chips_used.get(chip, []))
        plan = ChipPlan(chip=chip, available=chip_open(upcoming_gw, used),
                        used=used, expires_gw=half_end,
                        rivals_used=(rival_chips or {}).get(chip),
                        rivals_total=n_rivals, start_gw=upcoming_gw,
                        closing=last == half_end)
        if plan.available:
            # An activated chip is locked to the upcoming GW, and the others
            # are locked out of it.
            weeks = ([upcoming_gw] if chip == active
                     else scan[1:] if active else scan)

            def value(gw, chip=chip):
                if chip == "freehit":
                    return _value_freehit(current, players, gw, budget, costs)
                if chip == "wildcard":
                    return _value_wildcard(current, players, gw, budget,
                                           must_include, credit_end, costs)
                if chip == "bboost":
                    return _value_bboost(current, gw)
                return _value_tc(current, gw)
            # Each Free Hit / Wildcard week is an independent solve; CBC runs
            # as a subprocess, so threads overlap them.
            with ThreadPoolExecutor(max_workers=SOLVE_WORKERS) as pool:
                for gw, v in zip(weeks, pool.map(value, weeks)):
                    if v is None:
                        continue
                    if chip == "wildcard":
                        plan.weekly[gw] = v
                        plan.credit_end = credit_end
                        v = sum(v.values())
                    plan.values[gw] = round(v, 1)
            ranked = sorted(plan.values, key=plan.values.get, reverse=True)
            if ranked:
                plan.best_gw = ranked[0]
                plan.runner_up_gw = ranked[1] if len(ranked) > 1 else None
                top = plan.values[ranked[0]]
                second = plan.values[ranked[1]] if len(ranked) > 1 else 0.0
                plan.clear = top - second >= max(CLEAR_MARGIN, CLEAR_FRACTION * abs(top))
        plans.append(plan)

    live = [p for p in plans if p.available and (p.values or p.chip == active)]
    for p in live:
        if p.chip == active:
            # Its week is settled whatever it is now "worth": once the new
            # squad is entered the gain over it is zero or negative.
            p.planned_gw = upcoming_gw
    free = [p for p in live if p.chip != active and p.values]
    for chip, gw in _assign(free, prefer_early=last == half_end).items():
        next(p for p in free if p.chip == chip).planned_gw = gw
    if last == half_end:
        for p in live:
            p.spare_weeks = len(scan) - len(live)
    # The Free Hit squad itself, for the week it is planned (or active): a
    # chip recommendation is no use without the team to enter. Before its week
    # this is a preview that is rebuilt on every run.
    fh = next((p for p in live if p.chip == "freehit"), None)
    week = fh and (upcoming_gw if fh.chip == active
                   else fh.planned_gw or fh.best_gw)
    if week:
        fh.draft = freehit_draft(current, players, week, budget, costs,
                                 upcoming_gw)
    return plans


def _assign(plans: list[ChipPlan], prefer_early: bool = False) -> dict[str, int]:
    """A gameweek for each chip, at most one chip per gameweek, maximising the
    total points gained. A chip is left out only when no week remains for it
    (or every week would lose points). A Free Hit played after the Wildcard
    replaces the wildcarded squad for that week, so that week's wildcard gain
    is not counted twice.

    ``prefer_early`` (the chips are near expiry): schedules whose totals are
    within the "clear" margin of the best are treated as level — the
    projections cannot separate them — and the tie goes to the one that plays
    every chip, plays the Wildcard soonest (its gain is the only one that
    keeps paying), then holds the Free Hit for its LATEST level week (user's
    call, GW17 2026: a Free Hit kept back can still answer injuries and
    rotation, and playing it early undoes that week's transfers), and
    otherwise uses the earlier weeks. Otherwise the highest total wins and
    only exact ties go to the earlier weeks."""
    by_chip = {p.chip: p for p in plans}
    names = list(by_chip)
    scored: list[tuple[float, dict[str, int]]] = []
    for combo in product(*[[None, *by_chip[c].values] for c in names]):
        weeks = [g for g in combo if g is not None]
        if len(weeks) != len(set(weeks)):
            continue
        pick = {c: g for c, g in zip(names, combo) if g is not None}
        total = sum(by_chip[c].values[g] for c, g in pick.items())
        wc, fh = pick.get("wildcard"), pick.get("freehit")
        if wc is not None and fh is not None and fh > wc:
            total -= by_chip["wildcard"].weekly.get(wc, {}).get(fh, 0.0)
        scored.append((round(total, 6), pick))
    if not scored:
        return {}
    top = max(t for t, _ in scored)
    if not prefer_early:
        return max(scored, key=lambda tp: (tp[0], len(tp[1]),
                                           -sum(tp[1].values())))[1]
    level = [tp for tp in scored
             if tp[0] >= top - max(CLEAR_MARGIN, CLEAR_FRACTION * abs(top))]
    return max(level, key=lambda tp: (
        len(tp[1]), -tp[1].get("wildcard", 99), tp[1].get("freehit", 0),
        -sum(g for c, g in tp[1].items() if c != "freehit"), tp[0]))[1]


def rival_chip_counts(league, exclude_entry: int, upcoming_gw: int) -> tuple[dict[str, int], int]:
    """How many Varsical rivals have already played each chip this half.
    Only rivals whose history was fetched (those with a team) are counted."""
    half = 1 if upcoming_gw <= FIRST_HALF_END else 2
    rivals = [r for r in league.rows if r.entry_id != exclude_entry and r.team]
    counts = {c: sum(1 for r in rivals
                     if any((1 if g <= FIRST_HALF_END else 2) == half
                            for g in r.chips.get(c, [])))
              for c in CHIPS}
    return counts, len(rivals)
