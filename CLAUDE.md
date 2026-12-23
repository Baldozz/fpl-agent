# CLAUDE.md — context for AI agents working on this repo

This file orients Claude Code (or any AI agent) working in this repository.

## What this project is

An **advisory** Fantasy Premier League agent. It ingests free FPL data + free
football-news RSS, projects points, and outputs a rules-legal squad with
captain/bench recommendations as a Markdown report per gameweek. It never
submits teams or makes transfers. Its only authenticated call is a read-only
`my-team` fetch (user-requested; reuses the fpl_mcp token) — recommendations are
entered manually by the human. Keep it that way unless the user explicitly asks
for account automation (which needs their credentials and carries account risk).

## Where we stand: the approach has not paid off

Read this before proposing or judging any change. Numbers are after GW15
(2026-12-18); `python3 scripts/season_review.py` reprints them — re-run it and
update this section when the picture moves.

| | Us | Benchmark |
|---|---|---|
| Season points | 766 | 790 = the average FPL manager, summed weekly (−24) |
| Overall rank | 6.04m of 11.44m | bottom half (53% of managers are ahead) |
| Varsical league | 16th of 17 | leader 931 (−165); rivals' mean 860 (−94); 15th is 55 ahead |
| Weeks above the global average | 8 of 15 | |
| Chips played | 1 (Bench Boost GW11: 8 bench pts) | rivals average 2.8 each |
| The agent's own from-scratch XI (`reports/`), scored in hindsight | 779 | 790 — an XI re-picked freely every week still lost to the average |

**This is the agent's result, not an execution gap.** The GW1 team was the
report's XI verbatim, and since then the user has made roughly the one free
transfer a week the plan card shows, taken no hits, played the 3-4-3 and
captained Haaland in 14 weeks of 15. So the design described in the rest of
this file is what produced these numbers. Its rationale reads convincingly,
but every paragraph of it was written before there was any outcome to check
it against. Treat it as a set of hypotheses that have so far failed to beat an
average manager, not as a baseline to protect.

This file also does not make the picks: the code does. Recording here that the
approach failed changes nothing on the pitch until the work below is built.

**Where the 94 points to the rivals' mean went** (us vs their mean): defenders
191 vs 219, midfielders 228 vs 257, forwards 181 vs 218, armband bonus 97 vs
103, keepers level (69 vs 68). The gap is spread across the ten non-captain
outfield slots, i.e. which mid-priced players were owned and for how long.

**What is not the problem**, so don't spend effort there: captaincy (Haaland
in 14 weeks of 15, like most rivals — the `pick_captain` machinery has made
no measurable difference); points hits (none taken); how the money is split (GK
£11.1m / DEF 26.8 / MID 33.4 / FWD 26.9 vs rivals' 9.7 / 26.3 / 35.2 / 30.4,
bench value £20.8m vs £20.6m); the formation (3-4-3 is the rivals' most-used
shape too, 46% of their line-ups).

**What the evidence points at, in the order to work on it:**

1. **Chips were being left to expire** (calendar fixed 2026-12-18; the Bench
   Boost part is still open). One chip per half-season, and the first-half
   set dies after GW19. With Free Hit, Wildcard and Triple Captain all
   unplayed and four gameweeks left, the calendar showed "No clear week yet —
   Hold" for all three and pencilled the Wildcard in for GW19, the last week
   possible: it only called a week that beat the runner-up by a margin, had no
   notion that an unplayed chip is worth zero, and scored the Wildcard on a
   moving five-week window, so waiting never cost anything. `chips.py` now
   schedules every chip once the expiry is within the scan and credits the
   Wildcard for every week it is in place (see its row below). Still open:
   Bench Boost is valued as the projected points of a bench the squad design
   deliberately fills with non-playing fodder, so it was played for 8 points;
   it needs a week planned around a playing bench. And the chip values are
   the same unvalidated projections as everything else — the schedule is
   right to play the chips, not evidence of what they will score.
2. **Repair is too slow.** GW1 scored 32 against an average of 50 and the
   squad never caught up: `transfers.best_plan` recommends only the single top
   one-for-one swap, even with three free transfers banked (GW16), and
   one-for-one swaps cannot express "sell A down to fund B up". At GW16 the
   wildcard draft stood 37 projected points (over 5 GWs) above the owned
   squad and the advice was still to hold it; 13 of 16 rivals had wildcarded
   by GW10. The individual transfers were fine (bought players outscored sold
   ones by 93 over the following five weeks, across 12 moves) — there were
   too few of them.
3. **The projections have no demonstrated edge, and nothing measures them.**
   No projection is logged, so no model change can be shown to help. Before
   tuning anything, save every player's projection at each deadline and score
   it against what happened (rank correlation and calibration by position and
   price), alongside naive baselines such as season points per 90 and
   `ep_next` alone. Leads from this season, to test rather than assume:
   - with two playing keepers, the one started was the lower scorer 6 weeks
     of 10 and the higher once (37 pts started, 62 benched) — Raya was
     preferred to Verbruggen. That looked like the team-strength and mismatch
     multipliers over-rating big-club assets, but a first backtest
     (`scripts/backtest_signals.py`, cutoffs GW6–11) says the multipliers
     help slightly overall (rank correlation with the next five gameweeks
     0.21 → 0.26 on points per game), so leave them alone until the full
     projection is logged. The same run found recent form × fixtures the best
     simple signal for forwards (0.29), price about as informative as points
     per game for midfielders and forwards, and nothing that predicts
     midfielders well (≤0.20);
   - Palmer was held 11 gameweeks for 37 points at £9.5m (3.4 a start): the
     underlying-stats regression and `ep_next` keep faith with a premium long
     after his returns have gone;
   - the pinned 3-4-3 forces a third forward, who has been a sub-£6m player
     returning 1–2 points (Kostoulas 10 pts in 7 starts, Igor Jesus 12 in 5);
   - De Cuyper (15 of 16 rivals own him, 91 pts, the top-scoring defender)
     was in the report's XI most weeks from GW2 and never reached the squad —
     a transfer-pace failure (point 2) more than a projection one.
4. **Start-probability inputs were corrupted** (fixed 2026-12-18, keep
   watching). Grok, the highest-precedence signal, was filling its answer from
   training memory ("Son — Spurs", "Isak — Newcastle", "Bowen — West Ham"),
   and the name matcher's substring test applied "Son" to 32 players. The
   prompt now carries the current squads and items are applied by name + club
   (see the `grok.py` row). `overrides.json` entries have no expiry: two from
   August (Mukiele 0.0, Guéhi 0.5 "for GW1") stayed applied for 15 gameweeks
   while both players started 13–14 games; they were removed. Give hand
   overrides an end gameweek or date.
5. **League position is not used.** Varsical ownership only annotates
   options. Sitting 16th, copying the template cannot close a 94-point gap,
   but differentials only help if the projections behind them have an edge
   (point 3). How much risk to take to climb is the user's call — put the
   trade-off to them with numbers rather than deciding it either way.

**How to work given all this.** Prefer measuring to reasoning: a change is
worth making when the logged projections or the scorecard say so, not because
the argument for it is appealing — fifteen weeks of appealing arguments
produced this table. Prefer fixing how chips and transfers are used over
adding another multiplier or tie-break to the model. Be plain with the user
about where things stand: lead with the scorecard, and present projected gains
("+37 xPts") as the unvalidated estimates they are. The rules marked as the
user's own (keeper pair, MID/FWD armband, the injury armband rule, no
recommended hits, the Grok call window, Haaland in `must_include`) stay in
force until the user changes them; where the evidence says one of them is
costing points — a first-choice keeper costing £4.9–6.2m sits on the bench
every week, in a pair costing £11.1m against the rivals' £9.7m — show them
the numbers and ask.

## The competition rules encoded here

- Squad of 15: **2 GK, 5 DEF, 5 MID, 3 FWD**.
- Budget **£100.0m** (`now_cost` is in tenths of a million: `60` = £6.0m).
- **Max 3 players from any one club.**
- Starting XI of 11: exactly 1 GK; 3–5 DEF; 2–5 MID; 1–3 FWD.
- Captain scores **2×**; if the captain doesn't play, the vice-captain does.
- Bench players auto-sub in (in listed order) for starters who don't play.
- **User's keeper rule:** the 2 GKs are both first choice at their clubs, OR the starter + his own club's #2 (never a #3, never another club's backup). `model.rank_keepers` sets `gk_rank` (starts → minutes → price, unavailable last; `overrides.json` `keeper_order` pins a club's depth), `model.keepers_ok` checks a pair; enforced in the ILP (a #2 never starts), greedy fallback, transfer options (pair-repairing moves tagged) and wildcard. If it makes the bench cap infeasible, `optimize_ilp` relaxes the cap by `BENCH_CAP_STEPS` and logs it.
- These live in `fpl_agent/optimizer.py` as hard constraints — change carefully.

## Architecture

| File | Responsibility |
|------|----------------|
| `cli.py` / `__main__.py` | `python -m fpl_agent` entry point. |
| `api.py` | Fetch `bootstrap-static` and `fixtures` from the public FPL API; 1-hour on-disk cache in `data/`. No auth. |
| `model.py` | `Player` dataclass + `score_players()` — expected points from form/fixtures/team-strength/start-probability. |
| `optimizer.py` | ILP (PuLP/CBC): maximise XI points, minimise bench cost; greedy fallback; XI/captain/bench. |
| `news.py` | Free Premier League RSS feeds → headlines relevant to the squad / injuries. |
| `grok.py` | xAI **Responses API** (`/v1/responses`) with server-side `x_search` → live-X start-probability signals + headlines. **Cost driver is the search, not the model** (measured 2026-11-05: ~half a cent per X post fetched; tokens ~20%, reasoning ~0): pinned non-reasoning `MODEL` (`grok-4.20-0309-non-reasoning`; legacy names like `grok-4-latest` silently alias to whatever xAI picks), `x_search` only, `max_turns`=`GROK_MAX_TURNS` (2) with `parallel_tool_calls` off → ~2 searches, ~$0.12 per call. Optional; needs `XAI_API_KEY` + credits. **Frozen outside the 3 days before a deadline** (`CALL_WINDOW`=72 h, user's rule): no calls then — the GW's last answer is served if any, else overrides + RSS only. Inside the window answers are cached per GW for `cache_ttl(deadline)`: 12 h, then 4 h in the last day, and no new calls 00–07 local (`QUIET_HOURS`) — ~9-10 paid calls (~$1.15) per GW (each is an agentic X+web search). Every call's bill (`usage.cost_in_usd_ticks`, 1e-10 USD) is printed and appended to gitignored `data/grok_costs.jsonl` (with `gw`; a timed-out call is logged at `ASSUMED_FAILED_CALL_USD` since xAI likely still bills it). **Spend guard** (`budget_block`, checked before every paid call): month total ≥ `GROK_MONTHLY_BUDGET_USD` ($10 backstop; congested months have 5 GWs) or GW calls ≥ `GROK_MAX_CALLS_PER_GW` (12) → serve the stale cache, no request; a failed call backs off 2 h (24 h on 401/402/403/429) via `data/grok_fail.json`; CI (`GITHUB_ACTIONS`) never makes paid calls. The cache is `state/grok_gw{n}.json` (fetch time inside the file, committed by `auto_update.sh`) so CI reuses the local answer. **Grounding (2026-12-18):** left to itself Grok answers from training memory — players at clubs they left, clubs no longer in the league, regular starters listed as "nailed". `grok._prompt` therefore gives it today's date, the deadline and the current squads (`agent._grok_roster`: each club's `GROK_ROSTER_PER_CLUB`=18 most-used players plus anyone ≥2% owned, ~370 names), and asks only for players a post from the last `NEWS_DAYS` (4) says something about, each with `name` + `club` code and a reason citing the post and its date; an empty list is a valid answer. Items with an unknown club are dropped, and `model.apply_start_signals` applies an item only to a player AT that club. Call size is unchanged (~21k input tokens, ~$0.11). If you edit the prompt, read the next `state/grok_gw{n}.json`: every reason should cite a dated post and every club should be right. NB: the old chat-completions `search_parameters` live-search is deprecated (410); `_extract_message` reads the `output[]` item whose `type=="message"`. |
| `overrides.py` + `overrides.json` | Human start-probability overrides the FPL API lacks, plus `must_include`, `keeper_order`, `chips_used`. Entries never expire — remove them when they stop being true. |
| `experts.py` | Free "GW tips" pages (Fantasy Football Hub, Fantasy Football Scout) → a text snippet and a keyword-count list of "clubs to target" for the dashboard's Expert Watch. Display only; it feeds nothing into the projections. |
| `strategy.py` | `best_formation` (the dashboard's formation table for the owned 15), `detect_dgw_bgw`, and the calendar-only `chip_advice` fallback. |
| `report.py` / `html_report.py` | Markdown report / standalone HTML page. `html_report.render_html` = pre-deadline recommendation; `render_live_html` = live actual-team scoreboard. |
| `agent.py` | Orchestration: `prepare_players` (shared scoring pipeline) + `build_digest` (tracker + captain + transfers) + `whatsapp_summary`. |
| `transfers.py` | Transfer advice vs the ACTUAL squad, judged over a multi-GW look-ahead (`Player.horizon_proj`, `model.LOOKAHEAD`=5, `--lookahead`): `transfer_options` (one-for-one swaps only, ranked; ≤`MAX_PER_SALE` per player sold; up to `MAX_OPTIONS`, page shows top `SHOWN_OPTIONS`=5 + a show-more button; with 0 FTs left every option shows its -4 and is listed if it nets `MIN_NET_FOR_HIT` (user's call) but `best_plan` holds; rank = net gain − `SPEND_PENALTY`/£m), `best_plan` (top free option = `Digest.moves`, so card/table/WhatsApp agree), `wildcard_draft` (squad ILP with look-ahead points + sale-value budget; **user's rule: spend it all** — a second pass, `_spend_up`, must leave ≤ `SPEND_STEPS` unspent, may give up `SPEND_TOLERANCE` (1%) of the XI's projection for pricier starters, and puts what the XI can't use into the bench, crediting bench points at `BENCH_PTS_WEIGHT`; owned players are charged at their SELLING price via `optimize_ilp(costs=…)`, the same price the budget credits them at — at `now_cost` the draft read "£0 left" while FPL showed £0.9m), `flagged_players` (feeds options + WhatsApp injury watch; no dashboard card). **Advice never buys a flagged player** (`model.fit_to_buy`: status `a`, chance 100 or unset) — not as a transfer in, not in the wildcard draft, Free Hit squad or chip values; `must_include` players are exempt. Selling prices from my-team (`live.selling_prices`) else now_cost, labelled **estimated**. Varsical ownership (`league.league_ownership`) only tags/annotates — it never changes the ranking. Wildcard draft is suppressed once the chip is used this half: public chip log ∪ my-team `chips` (incl. activated-for-next-GW) ∪ `overrides.json` `chips_used`. |
| `chips.py` | Chip calendar: values every remaining chip in every GW it can still be played (`SCAN_GWS`=8, capped at GW19 for first-half chips) from per-GW projections (`Player.gw_proj`, filled by `attach_lookahead(per_gw_horizon=PROJECTION_GWS)`). Free Hit = best one-week ILP squad − your best XI that week; Wildcard = the best squad for g..g+4, credited with its gain over yours in every week from g to a common end (last scanned week + 4), so a later week pays for the weeks spent with the weaker squad; Bench Boost = bench pts; Triple Captain = captain pts (all XIs best legal formation + MID/FWD captain). Weeks are chosen together, one chip per GW, for the highest total (`_assign` → `planned_gw`; a Free Hit after the Wildcard doesn't double-count that week). **Expiry:** an unplayed chip is worth nothing, so once the scan reaches the chip's expiry (`ChipPlan.closing`, ≤8 GWs left in the half) every chip gets a week and none is told to hold; schedules within the "clear" margin of the best count as level and the tie goes to playing every chip, the Wildcard soonest, the Free Hit LATEST (user's call, GW17 2026: kept back for injuries/rotation), then earlier weeks. A chip already activated for the upcoming GW owns that week whatever its value now reads (once the wildcard squad is entered its "gain" is ≤ 0, which once handed its week to the Triple Captain): it is `active`, and no other chip is valued or planned there. `ChipPlan.action` (`play` / `either` / `wait` / `hold` / `lost` / `active`) drives the dashboard verdicts, the one-line schedule and the WhatsApp line. A chip that is this gameweek's play also says how to play it on the FPL site and points at the squad to enter. **Dashboard sections:** while the Free Hit is unplayed, `chips.freehit_draft` → `ChipPlan.draft` → `html_report.render_freehit` shows the one-week squad for the week it is planned (a preview, rebuilt each run, until that week; the squad to pick once it is the upcoming GW or active), built like the wildcard draft (no flagged players, owned players at selling price, full spend). The Wildcard draft section shows until the Wildcard is active; once it is, it disappears unless the draft still beats the entered squad by `WILDCARD_STILL_GAIN`, when a short OUT/IN note remains (user's call, GW16 2026: "not needed any more now that I used it"). Further from expiry a week is only called when it is "clear" — best beats runner-up by `max(CLEAR_MARGIN, CLEAR_FRACTION·best)` — else "no clear week yet". Chip use merged from public log ∪ my-team ∪ `overrides.json chips_used`; `chip_open` = one per half. Rendered as the dashboard's Chip calendar (replaces the calendar-only `strategy.chip_advice`, kept as fallback). |
| `league.py` | Private-league monitor: paginated standings + each rival's live team. Chips come from the public history, which FPL updates only after a deadline; `cli._run_site` adds the user's OWN activated-for-next-GW chip (my-team / snapshot, `overrides.json chips_used`) to their row, shown dashed, and the My Team plan view shows it as a "Chip" stat. |
| `live.py` | The manager's ACTUAL entered team (`entry/{id}/event/{gw}/picks/`) + LIVE points (`event/{gw}/live/`), public endpoints; also `fetch_history` (tracker) and `fetch_squad_ids`. Team id via `--team-id`, `FPL_TEAM_ID`, or `~/.fpl-mcp/config.json`. `fetch_my_team` reads the AUTHENTICATED `my-team` view (pending transfers, bank, FT count) by reusing fpl_mcp's `~/.fpl-mcp` credentials; falls back to public last-deadline picks (CI). `agent._done_transfers` diffs it vs last picks → shown as ✓ DONE; once FTs are used the plan holds, but hit options stay listed. Each authenticated run writes `state/my_team.json` (ids + transfer counters, tagged with `current_gw`); credential-less builds (CI) fall back to that snapshot while it's in the SAME transfer window, then to public picks. `live.SQUAD_SOURCE` → `Digest.squad_source` → a provenance note on the transfer card. |
| `serve.py` | `--serve`: localhost:8765 server for `docs/`; `POST /refresh` rebuilds the site (the page's ↻ Refresh button, and its auto-refresh-on-open when `<body data-built>` is >10 min old). Both paths are gated on `location.hostname` being localhost — on Pages there is no server, and an auto-retry against a 405 would loop. A sessionStorage cooldown (2 min) stops a failed/no-op rebuild from re-triggering itself. |
| `scripts/auto_update.sh` | Scheduled local rebuild + push (launchd `com.baldozz.fpl-agent.update`, every 30 min; `.serve` keeps localhost:8765 alive). Only a LOCAL run has the FPL login, so this is what keeps the published page current; refuses to push when un-committed source changes exist. |
| `notify.py` | WhatsApp: `--mode deadline` (2h window) and `--mode monitor` (injury watch, deduped via `state/alerts.json`). |
| `scripts/backtest_signals.py` | Rank correlation of simple signals (points per game, form, price, each with and without the model's fixture multipliers) with points over the following five gameweeks, this season. The first piece of the measurement "Where we stand" asks for; it does not test `score_players` itself. |
| `scripts/season_review.py` | The scorecard behind "Where we stand": points vs the global average, league gap by position / armband / bench / chips, the `reports/` XI scored in hindsight, the keeper-pick record, chips left. Read-only, public endpoints. |

## Pages / CLI modes
**`--site` → `docs/index.html`** is the primary deliverable: ONE tabbed page
(Dashboard | My Team | League) via `render_site`, which composes the three body
fragments (`render_dashboard_html/‑league_html/‑live_html` all take
`full_document=False`/`embed=True`). The GW switcher toggles embedded `.gwpane`
divs client-side (no per-GW files). Standalone `--dashboard/--live/--league`
still exist. Team id: `FPL_TEAM_ID` / `--team-id` / `~/.fpl-mcp`. League id:
`FPL_LEAGUE_ID` / `--league-id` (Varsical = 1739086).

**Privacy:** the league page exposes rivals' teams and the repo/Pages site is
public — if that matters, make the repo private (Pages still works).

## The current squad design (unproven — see "Where we stand")

This section explains why the optimiser is shaped the way it is, so you can
change it without breaking it. It is the reasoning the design was built on,
not evidence that the design works: the from-scratch XIs it produced scored
below the global average over GW1–15.

You score the **starting XI (11), not the squad (15)** each week. The ILP
objective (`optimize_ilp`) is: XI projected points, plus an attacking-ceiling
bonus for started forwards (`ATTACK_CEILING`), plus a strong reward for bench
players who will actually PLAY (`cover = max(0, start_prob-0.5)`), minus a tiny
bench-cost term.

Why this shape (the user's FPL strategy as first stated; none of it has been
tested against results):
- **Bench must be cheap AND playing.** Cheap *playing* cover exists for
  defenders (£4.0-4.5m starters at weaker clubs). But a £4.5m
  midfielder/forward never starts — dead cover. So rewarding real cover pushes
  the bench toward cheap playing defenders/mids. (The reserve keeper was
  originally a £4.0m non-player; the user's keeper rule above replaced that,
  and the owned pair is now two first-choice keepers costing £11.1m.)
- That in turn favours an **attacking XI** (more forwards started = more
  goal-scorers). The default is a pinned **3-4-3** (`DEFAULT_FORMATION`, overridable
  with `--formation`); when formation is `free`, `ATTACK_CEILING` (1.0) tips
  near-ties to a 3-forward shape.
- **Cheap fodder stays a candidate:** players ≤ `FODDER_MAX_COST` (£4.5m) and available enter the ILP even at 0 projection — without the £4.0m reserve GK the `MAX_BENCH_COST` floor went infeasible and the solve silently fell back to greedy (GW7 2026).
- **Bench budget is hard-capped** at `MAX_BENCH_COST` (£16.5m = the rules floor;
  4 bench players min £4.0-4.5m each). At the floor the bench is cheap fodder that
  won't reliably play — that's intended (money in the XI). Raise the cap if you
  want a mostly-playing bench (~£17.5m). `BENCH_COST_WEIGHT` nudges cheaper within.
  The cap binds only on from-scratch solves (reports, wildcard draft, Free Hit
  value): transfer options don't enforce it, and the owned squad's bench has
  cost £19-21m since GW6. A fodder bench also makes Bench Boost near-worthless.
- **Forcing players in:** `must_include` (overrides.json) + `--include` resolve to
  ids and constrain `x_i == 1` in the ILP; forced players bypass the projected>0
  candidate filter. Used e.g. to guarantee a template premium like Haaland.
- **Points-per-million**: freed money upgrades the XI (`Player.value`).

**Critical wiring:** `optimize_ilp` returns BOTH the squad and the XI (from the
`s` starter variables). `build_squad` must use that XI — do NOT re-pick the XI
by raw points afterwards, or the cover/attacking logic (and thus the formation)
is silently discarded. `_pick_xi` is only for the greedy fallback.

## Predicting starts (the crux of FPL)

`Player.start_prob` (0..1) gates a player's projection (an injured/benched
player scores ~0). Signal precedence (low→high), layered via `overrides.merge`
in `cli.py`: **RSS < file override < Grok(X)**, with a `pin`ned file entry
beating everything; if none apply it falls back to the minutes model
(`_minutes_security`). `news.parse_start_signals` turns RSS headline TITLES into
negative-only start-prob signals (never promotes; title-only for precision). Add
knowledge the API lacks — unannounced injuries, rotation, nailed new signings —
to `overrides.json`, and take it out again when it stops being true: nothing
expires an entry (see "Where we stand", point 4).

Signals reach players through `model._match_players(players, name, club)`:
exact web_name, then surname, whole words only and accent-insensitive
('Odegaard' finds 'Ødegaard'). Grok items carry a club and apply only there;
file and RSS entries are name-only, and a name shared by two players updates
both. Grok may also promote a player (start_prob up to 1) — the prompt limits
that to players a recent post is actually about, but it is still the one
channel that can raise a projection on the strength of a single post.

## Interactive MCP (fantasy-pl-mcp)

`.mcp.json` wires in the community `fpl-mcp` server (23 tools) for interactive,
in-chat use — distinct from the automated agent. Its unique value over our direct
API client is **authenticated own-team access** (`get_my_current_team`,
`get_manager_transfer_history`, `suggest_captain`, etc.), enabling transfer/captain
advice grounded in the user's real squad now that a team is entered. Auth is a
one-time `fpl-mcp-config setup` (FPL refresh token → encrypted `~/.fpl-mcp/`,
never committed); token is the user's to install, not ours to extract.

**Auth fragility (bit us 2026-09-22):** fpl_mcp derives the encryption key from
machine identifiers (`uuid.getnode()` / hostname / user), so `credentials.enc`
becomes undecryptable when those change — it then silently falls back to the
**plaintext `~/.fpl-mcp/config.json` refresh_token**, which is a long-consumed
one. PingOne rotates refresh tokens on every use and revokes the family if a
consumed token is replayed, so exchanging it kills the live session for the MCP
too. `live._encrypted_store_readable()` therefore gates our auth on the
encrypted store decrypting; never exchange the legacy plaintext token.
On this Mac both inputs drifted by themselves (hostname came from the network,
`uuid.getnode()` is a random MAC on the internal `anpi1` interface), losing the
login repeatedly. Fix (2026-12-23): the HostName is pinned with `scutil`, and
`fpl_agent/fpl_mcp_stable.patch()` replaces the key material with the hardware
UUID (IOPlatformUUID) + user + home. Everything that reads or writes the store
must go through it: `.mcp.json` runs `scripts/fpl_mcp_stable.py`, `live.py`
calls `patch()`, and the login is saved with
`python3 scripts/fpl_mcp_stable.py setup` — plain `fpl-mcp-config setup` writes
a store nothing here can read. The `.mcp.json`
`command` is an absolute Python path for this machine — not portable to CI (the
GitHub Action never needs it; it uses the direct API only).

## Secrets

`XAI_API_KEY` (and any secret) lives in a **gitignored `.env`** or the
environment, and as a GitHub Actions secret for CI. **Never commit keys.**
`_load_dotenv()` in `cli.py` loads `.env` for local runs. Grok degrades to a
no-op (overrides + RSS only) when the key is missing or has no credits, or if
xAI's live-search endpoint is unavailable — keep that graceful fallback.

## The scoring model (where to tune)

`model.score_players()` computes `projected` per player:

- Base = weighted blend of `ep_next`, `points_per_game`, and live `form`
  (form only weighted once `season_started`).
- **Underlying regression:** once a player has ≥180 min, `_underlying_points(p)`
  (xG/xA per 90 × FPL points, Poisson clean-sheet from xGC, defensive
  contributions, saves, bonus rate, 1st-choice pens) is blended in at
  `UNDERLYING_WEIGHT` (0.55). Stops luck-driven hauls (e.g. a DEF goal from 0.2 xG)
  from topping the captaincy.
- **Captaincy is a separate ranking:** `model.captain_score` = projection +
  `CAPTAIN_CEILING_WEIGHT` × `attacking_upside` (xG/xA-derived points only, pens
  included). **User's standing rule: captain AND vice are MID or FWD only**
  (`CAPTAIN_POSITIONS`); GK/DEF get a -1000 offset so they rank below every
  eligible player but still order sensibly if no attacker is fit.
  **Captain + vice are chosen together** by `model.pick_captain` (used by
  `agent.build_digest`, `optimizer.build_squad`, `wildcard_draft`): value =
  P(start C)·score(C) + P(cameo C)·`CAMEO_POINTS` + P(0 min C)·P(V)·score(V).
  The armband only passes to the vice on 0 minutes, so a small doubt (Grok
  "possible rest" 0.9) no longer flips the armband; fit-but-rotated players
  split non-starts `CAMEO_SHARE` cameo / rest absent, injury-flagged ones are
  absent. Players with play=0 are excluded. **User's injury rule:** an
  injury-flagged player with chance ≤ `INJURY_ARMBAND_MAX_CHANCE` (50%) is never
  captain — the armband passes to the next best (he may still be vice); a
  75% knock or a rest doubt uses the expected-value logic. Projection alone captains a
  cheap defender with a cushy fixture over a premium striker with a hard one —
  correct on average, wrong for a 2× multiplier that wants the right tail.
- `_fdr_multiplier(fdr)` scales by fixture difficulty (1 easy … 5 hard).
- `_mismatch_multiplier(team_strength, opp_strength)` favours the stronger side of
  a fixture (top vs bottom) using the strength gap; dial via `MISMATCH_WEIGHT`.
  `attach_fixtures` records `opp_strength` (needs the `team_strength_map`).
- **Season-transition guard:** FPL's `minutes/starts/ppg/form` hold the CURRENT
  season only, so they're ~0 in the opening weeks (a team yet to play shows 0).
  `score_players(..., games_played)` therefore leans on `ep_next` and a fit-player
  start prior until ~4 games are in, then switches to live form + minutes model.
  `games_played = count of finished events`.
- `_availability_mult(status, chance)` zeroes injured/suspended players and
  scales "doubtful" ones by the published % chance of playing.
- `attach_fixtures()` sets each player's average FDR and fixture count over the
  chosen `--horizon` (double-gameweek aware via `n_fix`).

None of the weights above (`UNDERLYING_WEIGHT`, `MISMATCH_WEIGHT`, the FDR
slope, `CAPTAIN_CEILING_WEIGHT`, `ATTACK_CEILING`) was fitted to data; each was
set by argument. Don't tune them by argument again — build the projection log
and backtest described in "Where we stand" (point 3) first, then change what
the measurements say is wrong.

## Conventions

- Standard library + `requests`, `pulp`, `feedparser` only. Keep dependencies
  minimal. Everything is free and keyless except Grok, which is optional, paid
  (~$1 per gameweek) and guarded by the spend limits in `grok.py`; the agent
  must keep working without it.
- Prices are integers in tenths — divide by 10 for display (`Player.cost_m`).
- Element types: 1=GK, 2=DEF, 3=MID, 4=FWD.
- Player availability `status`: `a` available, `d` doubtful, `i` injured,
  `s` suspended, `u`/`n` unavailable.

## Running & verifying

```bash
python3 -m pip install -r requirements.txt
python3 -m fpl_agent --save            # writes reports/GW<n>.md
```
A valid run prints a squad costing ≤ £100.0m with 2/5/5/3 and ≤3 per club.
If you change the optimizer, verify those invariants still hold.

Those checks only say the output is legal. Whether it is any good is a separate
question, answered by `python3 scripts/season_review.py` (needs `FPL_TEAM_ID`
and `FPL_LEAGUE_ID`, or `--team-id` / `--league-id`). There are no unit tests.

Editing source in this checkout changes the live local build straight away:
launchd rebuilds from the working tree every 30 minutes, including any paid
Grok call that falls due. And while source changes are uncommitted,
`scripts/auto_update.sh` keeps building locally but stops pushing, so the
published Pages site goes stale until the work is committed.

## Weekly / automation notes

- Two builders write to the same repo. The **local launchd job**
  (`scripts/auto_update.sh`, every 30 min) has the FPL login and the Grok key,
  builds `--site --html`, and commits `docs/` + `state/`. The **GitHub Action**
  (`.github/workflows/weekly-report.yml`) has neither: it runs
  `--horizon 3 --save --no-grok` for `reports/GW<n>.md`, rebuilds the site
  with `--no-grok`, and sends the WhatsApp alerts.
- So `reports/` is an audit trail of the no-Grok, 3-GW-horizon recommendation,
  not of what the dashboard showed, and nothing records the dashboard's
  transfer or chip advice from one week to the next.
- Deadlines come from the API (`events[].deadline_time`); `current_and_next_event`
  picks the right gameweek automatically.

## Guardrails

- Do not add code that logs into FPL or submits a team without explicit user
  consent and their credentials.
- Keep the "advisory only / enter it yourself" disclaimer in generated reports.
- Don't hardcode a gameweek — always resolve the next deadline from the API.
