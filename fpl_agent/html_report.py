"""Render the gameweek recommendation as a polished, standalone HTML page.

The same template powers two outputs:
- ``docs/index.html`` (+ ``docs/GW<n>.html`` archive) for GitHub Pages, which
  updates every week when the agent runs.
- an optional body-only fragment for embedding elsewhere.

No external assets: all CSS is inlined and the layout is a "team sheet on a
pitch". Theme-aware (light/dark) via prefers-color-scheme + data-theme.
"""
from __future__ import annotations

import html
from datetime import datetime, timezone

from .model import Player
from .news import Headline
from .optimizer import Squad
from .transfers import SHOWN_OPTIONS

POS_ROWS = [(1, "Goalkeeper"), (2, "Defenders"), (3, "Midfielders"),
            (4, "Forwards")]
POS_ABBR = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def _formation(xi: list[Player]) -> str:
    c = {2: 0, 3: 0, 4: 0}
    for p in xi:
        if p.pos in c:
            c[p.pos] += 1
    return f"{c[2]}-{c[3]}-{c[4]}"


def _card(p: Player, *, captain=False, vice=False, bench_idx: int | None = None,
          reason_notes=True) -> str:
    badge = ""
    if captain:
        badge = '<span class="arm c" title="Captain (2x points)">C</span>'
    elif vice:
        badge = '<span class="arm v" title="Vice-captain">V</span>'
    elif bench_idx is not None:
        badge = f'<span class="arm b" title="Bench order">{bench_idx}</span>'
    flag = ""
    if p.news:
        flag = f'<span class="flag" title="{_esc(p.news)}">!</span>'
    notes = ""
    if reason_notes and p.reasons:
        chips = "".join(
            f'<span class="chip">{_esc(r)}</span>' for r in p.reasons)
        notes = f'<div class="chips">{chips}</div>'
    return f"""
      <div class="player{' cap' if captain else ''}">
        <div class="shirt" data-pos="{p.pos}">{badge}{flag}</div>
        <div class="pname">{_esc(p.name)}</div>
        <div class="pmeta"><span>{_esc(p.team_name)}</span>
          <span class="proj">{p.projected:.1f}</span></div>
        <div class="pprice">£{p.cost_m:.1f}m · {p.value:.1f}/£m</div>
        {notes}
      </div>"""


def _pitch(squad: Squad) -> str:
    rows = []
    for pos, _ in POS_ROWS:
        line = [p for p in squad.xi if p.pos == pos]
        line.sort(key=lambda p: p.projected, reverse=True)
        cards = "".join(
            _card(p, captain=p.id == squad.captain.id,
                  vice=p.id == squad.vice.id) for p in line)
        rows.append(f'<div class="line">{cards}</div>')
    return f'<div class="pitch">{"".join(rows)}</div>'


def _bench(squad: Squad) -> str:
    cards = "".join(_card(p, bench_idx=i, reason_notes=False)
                    for i, p in enumerate(squad.bench, 1))
    return f'<div class="bench-row">{cards}</div>'


def _news(headlines: list[Headline]) -> str:
    if not headlines:
        return ('<p class="muted">No squad-specific headlines from the free '
                'feeds right now. Check back closer to kickoff.</p>')
    items = []
    for h in headlines[:10]:
        if h.link:
            title = (f'<a href="{_esc(h.link)}" target="_blank" '
                     f'rel="noopener">{_esc(h.title)}</a>')
        else:
            title = f'<span>{_esc(h.title)}</span>'
        items.append(f'<li>{title}'
                     f'<span class="src">{_esc(h.source)}</span></li>')
    return f'<ul class="news">{"".join(items)}</ul>'


CSS = """
:root{
  --bg:#f4f7f4; --panel:#ffffff; --ink:#0b1411; --muted:#5c6b63;
  --line:#e2e8e3; --pitch1:#0f9d58; --pitch2:#0c8a4d; --green:#00b06a;
  --magenta:#e90052; --amber:#f2a900;
}
@media (prefers-color-scheme:dark){
  :root{ --bg:#0b1411; --panel:#111d18; --ink:#eaf2ee; --muted:#8fa79b;
    --line:#1e2e28; --pitch1:#0c6e3f; --pitch2:#0a5e36; }
}
:root[data-theme="light"]{ --bg:#f4f7f4; --panel:#ffffff; --ink:#0b1411;
  --muted:#5c6b63; --line:#e2e8e3; --pitch1:#0f9d58; --pitch2:#0c8a4d; }
:root[data-theme="dark"]{ --bg:#0b1411; --panel:#111d18; --ink:#eaf2ee;
  --muted:#8fa79b; --line:#1e2e28; --pitch1:#0c6e3f; --pitch2:#0a5e36; }

*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  line-height:1.5;-webkit-font-smoothing:antialiased}
.wrap{max-width:1040px;margin:0 auto;padding:24px 20px 64px}
a{color:var(--green)}
.muted{color:var(--muted)}
.tnum{font-variant-numeric:tabular-nums}

header.hero{display:flex;flex-wrap:wrap;align-items:flex-end;gap:18px;
  justify-content:space-between;padding:22px 24px;border-radius:16px;
  background:linear-gradient(135deg,var(--pitch1),var(--pitch2));color:#fff;
  box-shadow:0 10px 30px rgba(0,0,0,.18)}
.hero .gw{font-size:12px;letter-spacing:.22em;text-transform:uppercase;
  opacity:.85;font-weight:700}
.hero h1{margin:.15em 0 0;font-size:clamp(26px,5vw,40px);font-weight:800;
  letter-spacing:-.01em;text-wrap:balance}
.hero .sub{opacity:.9;font-size:14px;margin-top:4px}
.countdown{text-align:right}
.countdown .big{font-size:clamp(22px,4vw,32px);font-weight:800;letter-spacing:.02em}
.countdown .lbl{font-size:11px;text-transform:uppercase;letter-spacing:.18em;opacity:.85}

.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:12px;
  padding:14px 16px}
.stat .k{font-size:11px;text-transform:uppercase;letter-spacing:.14em;color:var(--muted);font-weight:700}
.stat .v{font-size:22px;font-weight:800;margin-top:2px}
@media(max-width:640px){.stats{grid-template-columns:repeat(2,1fr)}}

.captain{display:flex;align-items:center;gap:18px;margin:18px 0;padding:18px 20px;
  border-radius:14px;background:var(--panel);
  border:1px solid var(--line);border-left:5px solid var(--magenta)}
.captain .arm{position:static;width:38px;height:38px;font-size:16px}
.captain .txt .role{font-size:11px;letter-spacing:.16em;text-transform:uppercase;
  color:var(--magenta);font-weight:800}
.captain .txt .who{font-size:22px;font-weight:800}
.captain .vice{margin-left:auto;text-align:right;color:var(--muted);font-size:14px}
.captain .vice b{color:var(--ink)}

h2.sec{font-size:13px;text-transform:uppercase;letter-spacing:.16em;
  color:var(--muted);font-weight:800;margin:30px 0 12px}

.pitch{border-radius:16px;padding:22px 10px;
  background:
    repeating-linear-gradient(0deg,var(--pitch1),var(--pitch1) 46px,var(--pitch2) 46px,var(--pitch2) 92px);
  border:1px solid rgba(0,0,0,.15);box-shadow:inset 0 0 0 3px rgba(255,255,255,.12);
  display:flex;flex-direction:column;gap:14px}
.line{display:flex;justify-content:center;gap:clamp(8px,3vw,34px);flex-wrap:wrap}
.player{width:92px;text-align:center;color:#fff}
.player .shirt{position:relative;height:44px;width:44px;margin:0 auto 6px;
  border-radius:9px 9px 12px 12px;
  background:linear-gradient(#ffffff,#e9efe9);
  box-shadow:0 3px 8px rgba(0,0,0,.28)}
.shirt[data-pos="1"]{background:linear-gradient(#ffd54a,#f2a900)}
.shirt[data-pos="2"]{background:linear-gradient(#63d2ff,#2aa9e0)}
.shirt[data-pos="3"]{background:linear-gradient(#ffffff,#e9efe9)}
.shirt[data-pos="4"]{background:linear-gradient(#ff7aa8,#e90052)}
.player.cap .shirt{outline:2px solid #fff;outline-offset:2px}
.arm{position:absolute;top:-8px;right:-8px;width:22px;height:22px;border-radius:50%;
  display:grid;place-items:center;font-size:11px;font-weight:800;color:#fff;
  background:#333;box-shadow:0 1px 4px rgba(0,0,0,.4)}
.arm.c{background:var(--magenta)}
.arm.v{background:#7a2c8f}
.arm.b{background:#2a3b34}
.flag{position:absolute;bottom:-6px;left:-6px;width:18px;height:18px;border-radius:50%;
  background:var(--amber);color:#3a2a00;display:grid;place-items:center;
  font-weight:900;font-size:12px}
.pname{font-weight:800;font-size:13px;line-height:1.15;text-shadow:0 1px 3px rgba(0,0,0,.5)}
.pmeta{display:flex;justify-content:center;gap:6px;font-size:11px;
  text-shadow:0 1px 3px rgba(0,0,0,.5)}
.pmeta .proj{font-weight:800;font-variant-numeric:tabular-nums}
.pprice{font-size:11px;opacity:.9;font-variant-numeric:tabular-nums;
  text-shadow:0 1px 3px rgba(0,0,0,.5)}
.chips{display:flex;flex-wrap:wrap;gap:3px;justify-content:center;margin-top:4px}
.chip{font-size:9px;background:rgba(0,0,0,.35);padding:1px 6px;border-radius:20px;
  text-transform:uppercase;letter-spacing:.04em}

.bench-row{display:flex;gap:12px;flex-wrap:wrap;justify-content:center;
  background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px}
.bench-row .player{color:var(--ink)}
.bench-row .pname,.bench-row .pmeta,.bench-row .pprice{text-shadow:none}

ul.news{list-style:none;padding:0;margin:0;display:flex;flex-direction:column;gap:2px}
ul.news li{padding:10px 12px;border-bottom:1px solid var(--line);display:flex;
  flex-wrap:wrap;align-items:baseline;gap:8px;justify-content:space-between}
ul.news a{font-weight:600;text-decoration:none}
ul.news a:hover{text-decoration:underline}
ul.news .src{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.08em}

.method{background:var(--panel);border:1px solid var(--line);border-radius:14px;
  padding:16px 20px;color:var(--muted);font-size:14px}
.method b{color:var(--ink)}
footer{margin-top:34px;color:var(--muted);font-size:12px;text-align:center}
footer .disc{margin-top:8px}
"""

JS = """
(function(){
  var el=document.getElementById('cd');
  if(!el)return;
  var target=new Date(el.getAttribute('data-deadline')).getTime();
  function tick(){
    var d=target-Date.now();
    if(d<=0){el.textContent='DEADLINE PASSED';return;}
    var h=Math.floor(d/3.6e6),m=Math.floor(d%3.6e6/6e4),
        days=Math.floor(h/24);
    el.textContent = days>0 ? days+'d '+(h%24)+'h '+m+'m' : h+'h '+m+'m';
  }
  tick();setInterval(tick,30000);
})();
"""


def _body(squad: Squad, gw: int, deadline: str, season_started: bool,
          headlines: list[Headline]) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    try:
        dl = datetime.fromisoformat(deadline.replace("Z", "+00:00"))
        dl_h = dl.strftime("%a %d %b, %H:%M UTC")
    except Exception:
        dl_h = deadline
    mode = ("Live form + fixtures" if season_started
            else "Season opener — last-season output + FPL ep_next + fixtures")
    bank = (1000 - squad.total_cost) / 10
    return f"""
  <div class="wrap">
    <header class="hero">
      <div>
        <div class="gw">Gameweek {gw} · Recommendation</div>
        <h1>Your Team Sheet</h1>
        <div class="sub">Generated {now} · Deadline {dl_h}</div>
      </div>
      <div class="countdown">
        <div class="big tnum" id="cd" data-deadline="{_esc(deadline)}">—</div>
        <div class="lbl">until deadline</div>
      </div>
    </header>

    <section class="stats">
      <div class="stat"><div class="k">Formation</div>
        <div class="v tnum">{_formation(squad.xi)}</div></div>
      <div class="stat"><div class="k">Squad cost</div>
        <div class="v tnum">£{squad.total_cost/10:.1f}m</div></div>
      <div class="stat"><div class="k">In the bank</div>
        <div class="v tnum">£{bank:.1f}m</div></div>
      <div class="stat"><div class="k">Proj. XI (C×2)</div>
        <div class="v tnum">{squad.xi_projected:.1f}</div></div>
    </section>

    <div class="captain">
      <span class="arm c">C</span>
      <div class="txt">
        <div class="role">Captain · doubles his points</div>
        <div class="who">{_esc(squad.captain.name)}
          <span class="muted tnum" style="font-size:15px">
          {_esc(squad.captain.team_name)} · {squad.captain.projected:.1f} proj</span></div>
      </div>
      <div class="vice">Vice-captain<br><b>{_esc(squad.vice.name)}</b>
        · {squad.vice.projected:.1f}</div>
    </div>

    <h2 class="sec">Starting XI — {_formation(squad.xi)}</h2>
    {_pitch(squad)}

    <h2 class="sec">Bench — substitution order</h2>
    {_bench(squad)}

    <h2 class="sec">Team news — free RSS feeds</h2>
    {_news(headlines)}

    <h2 class="sec">How this XI was chosen</h2>
    <div class="method">
      Squad picked by <b>integer linear programming</b> to maximise projected
      starting-XI points within the £100.0m budget, the 2/5/5/3 quota and the
      max-3-per-club rule. Each projection blends FPL's own <b>ep_next</b>,
      last-season points-per-game and live form, then scales by <b>fixture
      difficulty</b> and <b>injury/availability</b>. Model mode: <b>{mode}</b>.
    </div>

    <footer>
      <div>Built by the FPL Agent · free FPL API + free football RSS ·
        <a href="https://github.com/Baldozz/fpl-agent">source on GitHub</a></div>
      <div class="disc">⚠️ Advisory only — enter the team yourself on the FPL
        site before the deadline. Not affiliated with the Premier League or FPL.</div>
    </footer>
  </div>"""


def _kit_url(team_code: int, pos: int) -> str:
    suffix = "_1" if pos == 1 else ""
    return ("https://fantasy.premierleague.com/dist/img/shirts/standard/"
            f"shirt_{team_code}{suffix}-66.png")


# FPL-style "Points" pitch: kit image, dark name bar, points bar underneath.
LIVE_CSS = """
.gwbar{display:flex;align-items:center;gap:10px;margin:14px 0 4px;flex-wrap:wrap}
.gwsel{font:inherit;font-weight:700;padding:8px 12px;border-radius:10px;
  border:1px solid var(--line);background:var(--panel);color:var(--ink)}
.fpitch{border-radius:16px;padding:18px 8px;
  background:repeating-linear-gradient(0deg,#0f9d58,#0f9d58 44px,#0c8a4d 44px,#0c8a4d 88px);
  box-shadow:inset 0 0 0 3px rgba(255,255,255,.12);display:flex;flex-direction:column;gap:12px}
.frow{display:flex;justify-content:center;gap:clamp(6px,2.4vw,26px);flex-wrap:wrap}
.fp{width:76px;text-align:center;position:relative}
.kitwrap{position:relative;height:50px;display:flex;align-items:center;justify-content:center}
.kitwrap img{height:50px;width:auto}
.kitwrap.nokit{border-radius:8px 8px 12px 12px;height:44px;width:44px;margin:3px auto 0}
.kitwrap.nokit[data-pos="1"]{background:linear-gradient(#ffd54a,#f2a900)}
.kitwrap.nokit[data-pos="2"]{background:linear-gradient(#63d2ff,#2aa9e0)}
.kitwrap.nokit[data-pos="3"]{background:linear-gradient(#fff,#e9efe9)}
.kitwrap.nokit[data-pos="4"]{background:linear-gradient(#ff7aa8,#e90052)}
.fp .nm{background:#2d0a31;color:#fff;font-size:11px;font-weight:700;
  border-radius:5px 5px 0 0;padding:3px 4px;margin-top:4px;white-space:nowrap;
  overflow:hidden;text-overflow:ellipsis}
.fp .pt{background:#fff;color:#2d0a31;font-weight:800;font-size:13px;
  border-radius:0 0 5px 5px;padding:2px;font-variant-numeric:tabular-nums}
.fp .mins{font-size:10px;color:#fff;text-shadow:0 1px 2px rgba(0,0,0,.6);margin-top:2px}
.fp.cap .nm{background:var(--magenta)}
.fp .band{position:absolute;top:-6px;right:6px;width:20px;height:20px;border-radius:50%;
  background:var(--magenta);color:#fff;font-size:11px;font-weight:800;display:grid;
  place-items:center;z-index:2;box-shadow:0 1px 4px rgba(0,0,0,.4)}
.fp .band.v{background:#7a2c8f}
.benchbar{background:var(--panel);border:1px solid var(--line);border-radius:14px;
  padding:14px 8px;display:flex;justify-content:center;gap:clamp(6px,3vw,26px);flex-wrap:wrap}
.benchbar .fp .mins{color:var(--muted);text-shadow:none}
.capx{color:#fff}
"""


def _live_card(p, captain_mult: int = 2) -> str:
    band = ('<span class="band">C</span>' if p.is_captain else
            '<span class="band v">V</span>' if p.is_vice else "")
    net = p.points * (p.multiplier or 1)
    capx = f'<span class="capx"> ×{p.multiplier}</span>' if p.multiplier > 1 else ""
    dim = "" if p.started_fixture else ' style="opacity:.5"'
    kit = _kit_url(p.team_code, p.pos)
    return f"""
      <div class="fp{' cap' if p.is_captain else ''}"{dim}>
        <div class="kitwrap" data-pos="{p.pos}">{band}<img src="{kit}"
          alt="{_esc(p.team_name)}" loading="lazy"
          onerror="this.remove();this.parentNode.classList.add('nokit')"></div>
        <div class="nm">{_esc(p.name)}</div>
        <div class="pt">{net}{capx}</div>
        <div class="mins">{p.minutes}&#39;</div>
      </div>"""


# ---- Planned (pre-deadline) pitch: kit + projected pts + form + next opponent ----
PLANNED_CSS = """
.fp .pmn{display:flex;flex-direction:column;gap:2px;margin-top:3px;font-size:10px;line-height:1.25}
.fp .pmn .frm{color:#fff;text-shadow:0 1px 2px rgba(0,0,0,.6);font-weight:700}
.fp .pmn .opp{display:inline-block;border-radius:4px;padding:0 4px;font-weight:800;color:#fff;
  align-self:center}
.opp.fdr1,.opp.fdr2{background:#1f9d57}.opp.fdr3{background:#5b6b7b}
.opp.fdr4{background:#d9772b}.opp.fdr5{background:#c02a4a}
.benchbar .fp .pmn .frm{color:var(--muted);text-shadow:none}
.fp .pflag{position:absolute;bottom:0;left:4px;width:18px;height:18px;border-radius:50%;
  background:#f2a900;color:#2d0a31;font-size:12px;font-weight:800;display:grid;
  place-items:center;z-index:2;box-shadow:0 1px 4px rgba(0,0,0,.4)}
.doubt{font-size:12px;margin:10px 0 0;padding:8px 10px;border-radius:8px;
  background:rgba(242,169,0,.14);color:inherit}
.pt.proj{background:#e9eef7;color:#1c2a3a}
:root[data-theme="dark"] .pt.proj{background:#1b2735;color:#dbe6f3}
/* Formation-shape list: each shape + the XI it actually picks */
.fshape{border-top:1px solid var(--line);padding:7px 0}
.fshape .fhd{display:flex;align-items:baseline;gap:8px}
.fshape .ff{font-weight:800;font-size:14px}
.fshape .fpts{margin-left:auto;font-weight:800;color:var(--muted)}
.fshape .fxi{font-size:11.5px;color:var(--muted);line-height:1.5;margin-top:2px}
.fshape .fsep{color:var(--green);font-weight:800}
.fshape.rec{background:rgba(31,157,87,.09);border-radius:10px;padding:8px 10px;
  border-top:none;margin:2px 0}
.fshape.rec .ff{color:#1f9d57}
.fshape.rec .fpts{color:#1f9d57}
.fshape.cur{opacity:.85}
"""


def _doubt_tip(p: dict) -> str:
    """Why a player is doubtful (FPL news / chance of playing), or "" if fit."""
    chance = p.get("chance")
    if not p.get("news") and (chance is None or chance >= 100):
        return ""
    news = p.get("news") or ""
    if chance is not None and chance < 100 and f"{chance}%" not in news:
        return " — ".join(x for x in (f"{chance}% chance of playing", news) if x)
    return news


def _planned_card(p: dict) -> str:
    """A pitch card for the upcoming GW: kit, name, projected pts, form + opponent.

    ``p`` keys: name, pos (1..4), code (team kit code), team (short name),
    form, proj, opp (short), ha ("H"/"A"), fdr (1..5), is_captain, is_vice.
    """
    band = ('<span class="band">C</span>' if p.get("is_captain") else
            '<span class="band v">V</span>' if p.get("is_vice") else "")
    flag = ""
    if _doubt_tip(p):
        flag = f'<span class="pflag" title="{_esc(_doubt_tip(p))}">!</span>'
    kit = _kit_url(p["code"], p["pos"])
    opp = f'{p["opp"]} ({p["ha"]})' if p.get("opp") else ""
    oppcls = f' fdr{int(p["fdr"])}' if p.get("fdr") else ""
    return f"""
      <div class="fp{' cap' if p.get('is_captain') else ''}">
        <div class="kitwrap" data-pos="{p['pos']}">{band}{flag}<img src="{kit}"
          alt="{_esc(p['team'])}" loading="lazy"
          onerror="this.remove();this.parentNode.classList.add('nokit')"></div>
        <div class="nm">{_esc(p['name'])}</div>
        <div class="pt proj">{p['proj']}</div>
        <div class="pmn"><span class="frm">form {p['form']}</span>
          <span class="opp{oppcls}">{_esc(opp)}</span></div>
      </div>"""


def render_planned_pitch(players: list[dict], *, gw: int, deadline: str = "",
                         entry_name: str = "My Team", manager: str = "",
                         formation: str = "", xi_points: float | None = None,
                         stats: list[tuple[str, str]] | None = None,
                         note: str = "", embed: bool = False) -> str:
    """Render the upcoming-GW squad on the pitch (projected pts + form + opponent)."""
    starters = [p for p in players if not p.get("on_bench")]
    bench = [p for p in players if p.get("on_bench")]

    def line(pos):
        cards = "".join(_planned_card(p) for p in starters if p["pos"] == pos)
        return f'<div class="frow">{cards}</div>'
    pitch = f'<div class="fpitch">{"".join(line(pos) for pos,_ in POS_ROWS)}</div>'
    benchbar = f'<div class="benchbar">{"".join(_planned_card(p) for p in bench)}</div>'
    doubtful = [p for p in players if _doubt_tip(p)]
    doubt_html = ""
    if doubtful:
        items = "; ".join(f'<b>{_esc(p["name"])}</b> ({_esc(_doubt_tip(p))})'
                          f'{" – bench" if p.get("on_bench") else ""}'
                          for p in doubtful)
        doubt_html = f'<p class="doubt">⚠️ Doubtful: {items}</p>'
    statrow = ""
    if stats:
        statrow = ('<section class="stats">'
                   + "".join(f'<div class="stat"><div class="k">{_esc(k)}</div>'
                             f'<div class="v tnum">{_esc(v)}</div></div>' for k, v in stats)
                   + '</section>')
    big = f"{xi_points}" if xi_points is not None else "—"
    note_html = (f'<p class="muted" style="font-size:11.5px;margin-top:10px">{note}</p>'
                 if note else "")
    content = f"""
    <header class="hero">
      <div>
        <div class="gw">Gameweek {gw} · Your team (planned)</div>
        <h1>{_esc(entry_name)}</h1>
        <div class="sub">{_esc(manager)} · projected pts · pre-deadline</div>
      </div>
      <div class="countdown"><div class="big tnum">{big}</div>
        <div class="lbl">XI projected · {_esc(formation)}</div></div>
    </header>
    {statrow}
    <div class="card"><h3>Your XI · {_esc(formation)}</h3>{pitch}{doubt_html}
      <h3 style="margin-top:14px">Bench</h3>{benchbar}{note_html}</div>"""
    return content


def _xi_line(xi) -> str:
    """Format an XI as position-grouped names: GK · DEF · MID · FWD."""
    groups = {"GK": [], "DEF": [], "MID": [], "FWD": []}
    for p in xi:
        groups.get(p.position, groups["MID"]).append(_esc(p.name))
    return " &nbsp;<span class='fsep'>·</span>&nbsp; ".join(
        ", ".join(groups[k]) for k in ("GK", "DEF", "MID", "FWD") if groups[k])


def render_formation_card(rec) -> str:
    """Dashboard card for a strategy.FormationRec: each shape with its actual XI."""
    if rec is None or not getattr(rec, "formation", None) or rec.formation == "—":
        return ""
    gain = rec.gain
    gtag = (f'<span style="font-size:13px;font-weight:700;color:#1f9d57"> '
            f'+{gain} proj vs your current XI</span>' if gain and gain > 0 else "")
    bench_names = ", ".join(_esc(p.name) for p in rec.bench)
    shapes = ""
    for f, pts, xi in rec.alternatives:
        is_rec = f == rec.formation
        shapes += (
            f'<div class="fshape{" rec" if is_rec else ""}">'
            f'<div class="fhd"><span class="ff">{_esc(f)}'
            f'{" ✅" if is_rec else ""}</span>'
            f'<span class="fpts tnum">{pts}</span></div>'
            f'<div class="fxi">{_xi_line(xi)}</div></div>')
    if rec.current_xi:
        shapes += (
            f'<div class="fshape cur"><div class="fhd">'
            f'<span class="ff">Your current XI ({_esc(rec.current_formation)})</span>'
            f'<span class="fpts tnum">{rec.current_points}</span></div>'
            f'<div class="fxi">{_xi_line(rec.current_xi)}</div></div>')
    note = (f'<p class="muted" style="font-size:11px;margin-top:8px">{_esc(rec.note)}</p>'
            if rec.note else "")
    return (f'<div class="card"><h3>🧩 Recommended formation</h3>'
            f'<p style="font-size:22px;margin:.1em 0 2px;font-weight:800">'
            f'{_esc(rec.formation)}{gtag}</p>'
            f'<p class="muted" style="font-size:11.5px;margin:0 0 8px">'
            f'Bench: {bench_names}</p>{shapes}{note}</div>')


def render_chip_card(rec, chips_available: set[str] | None = None) -> str:
    """Dashboard card for a strategy.ChipRec (chip timing)."""
    if rec is None:
        return ""
    from .strategy import label_chip
    head = f"Play {label_chip(rec.chip)}" if rec.play else "Hold all chips"
    guide = ("<ul style=\"font-size:12.5px;margin:.2em 0;padding-left:18px;line-height:1.7\">"
             "<li><b>Triple Captain</b> &amp; <b>Bench Boost</b> → a <b>double</b> gameweek</li>"
             "<li><b>Free Hit</b> → a <b>blank</b> gameweek (or an injury crisis)</li>"
             "<li><b>Wildcard</b> → a fixture swing / when 4+ transfers pile up</li></ul>")
    avail = ""
    if chips_available:
        labels = {"wildcard": "Wildcard", "freehit": "Free Hit",
                  "3xc": "Triple Captain", "bboost": "Bench Boost"}
        got = " · ".join(labels[c] for c in ("wildcard", "freehit", "3xc", "bboost")
                         if c in chips_available)
        avail = (f'<p style="font-size:12px;margin:.5em 0 0"><b>Available:</b> {got} '
                 f'<span class="muted">(unused)</span></p>')
    return (f'<div class="card"><h3>🃏 Chip strategy</h3>'
            f'<p style="font-size:20px;margin:.1em 0;font-weight:800">{_esc(head)}</p>'
            f'<p class="muted" style="font-size:12.5px;margin:.3em 0 8px">{_esc(rec.reason)}</p>'
            f'{guide}{avail}</div>')


DASH_CSS = """
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:760px){.grid2{grid-template-columns:1fr}}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.card h3{margin:0 0 10px;font-size:13px;text-transform:uppercase;letter-spacing:.14em;color:var(--muted)}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line)}
th{font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted)}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
.move{display:flex;align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid var(--line);flex-wrap:wrap}
.pill{display:inline-block;padding:2px 9px;border-radius:20px;font-size:12px;font-weight:700}
.out{background:rgba(233,0,82,.14);color:var(--magenta)}
.in{background:rgba(0,176,106,.16);color:var(--green)}
.pill.ok{background:var(--green);color:#fff}
.move.done .pill.out,.move.done .pill.in{opacity:.75}
.gain{margin-left:auto;font-weight:800;color:var(--green);font-variant-numeric:tabular-nums}
.flag-list span{display:inline-block;background:rgba(242,169,0,.16);color:#8a6a00;
  padding:3px 9px;border-radius:20px;font-size:12px;margin:2px 4px 2px 0}
.hold{color:var(--green);font-weight:700}
.srcnote{font-size:12px;color:var(--muted);background:rgba(242,169,0,.10);
  border-left:3px solid rgba(242,169,0,.6);padding:7px 10px;border-radius:0 8px 8px 0;margin:0 0 10px}
.me{background:rgba(0,176,106,.10)}
.mv-up{color:var(--green)} .mv-dn{color:var(--magenta)} .mv-eq{color:var(--muted)}
.btnrow{display:flex;gap:10px;flex-wrap:wrap;margin:8px 0 4px}
.btn{display:inline-block;padding:8px 14px;border-radius:10px;border:1px solid var(--line);
  text-decoration:none;color:var(--ink);font-weight:600;font-size:13px}
"""


LEAGUE_CSS = """
/* Chips-used columns */
.chip-c{text-align:center;white-space:nowrap;padding-left:4px;padding-right:4px}
th.chip-c{font-size:10px;letter-spacing:.04em}
.chipgw{display:inline-block;min-width:19px;padding:1px 4px;margin:0 1px;
  border-radius:6px;font-size:11px;font-weight:800;font-variant-numeric:tabular-nums;
  background:rgba(242,169,0,.18);color:#8a6a00}
.chipgw.live{background:var(--magenta);color:#fff}
.chipgw.next{background:transparent;color:var(--green);outline:1.5px dashed var(--green);outline-offset:-1.5px}
@media(max-width:560px){.chip-c{display:none}}

/* Insight strip */
.insight{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:16px 0 4px}
@media(max-width:760px){.insight{grid-template-columns:1fr}}
.ins{background:var(--panel);border:1px solid var(--line);border-radius:14px;
  padding:14px 16px;position:relative;overflow:hidden}
.ins::before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;
  background:linear-gradient(var(--green),var(--pitch2))}
.ins .ik{font-size:11px;text-transform:uppercase;letter-spacing:.1em;color:var(--muted);font-weight:800}
.ins .iv{font-size:19px;font-weight:800;margin:3px 0 1px;letter-spacing:-.01em}
.ins .im{font-size:12px;color:var(--muted)}

/* League table */
.ltable{width:100%;border-collapse:collapse}
.ltable thead th{position:sticky;top:0;background:var(--panel);z-index:1}
.lrow{cursor:default;transition:background .12s}
.lrow.expandable{cursor:pointer}
.lrow.expandable:hover{background:rgba(0,176,106,.07)}
.lrow td{border-bottom:1px solid var(--line);padding:9px 8px;vertical-align:middle}
.lrow.me{background:rgba(0,176,106,.12)}
.lrow.me td:first-child{box-shadow:inset 3px 0 0 var(--green)}
.mgr{display:flex;align-items:center;gap:8px}
.caret{color:var(--muted);font-size:11px;transition:transform .15s;display:inline-block;opacity:0}
.expandable .caret{opacity:.7}
.lrow.open .caret{transform:rotate(90deg);color:var(--green)}

/* Power bar */
.pwrap{display:flex;align-items:center;gap:8px;min-width:150px}
.pbar{flex:1;height:8px;border-radius:6px;background:var(--line);overflow:hidden;min-width:60px}
.pbar span{display:block;height:100%;border-radius:6px;
  background:linear-gradient(90deg,var(--pitch2),var(--green))}
.pval{font-weight:800;font-size:13px;min-width:24px;text-align:right}
.prank{font-size:10px;font-weight:800;color:var(--muted);background:var(--line);
  border-radius:20px;padding:1px 7px}

/* Expanded rival squad */
tr.detail{display:none}
tr.detail.open{display:table-row}
tr.detail>td{padding:0 8px 12px !important;border:none !important}
.rgrid{display:grid;grid-template-columns:2fr 1fr;gap:14px;
  background:var(--bg);border-radius:12px;padding:12px 14px;margin-top:2px}
@media(max-width:640px){.rgrid{grid-template-columns:1fr}}
.rsum{display:flex;gap:16px;padding:8px 12px;margin-top:2px;font-size:12px;color:var(--muted);
  background:var(--bg);border-radius:10px 10px 0 0;border-bottom:1px dashed var(--line)}
.rsum b{color:var(--green);font-size:15px;margin-left:3px}
.rgrid{border-radius:0 0 12px 12px}
.rhd{font-size:10px;text-transform:uppercase;letter-spacing:.12em;color:var(--muted);
  font-weight:800;margin-bottom:6px}
.rpl{display:flex;align-items:center;gap:8px;padding:4px 0;font-size:13px;
  border-bottom:1px solid var(--line)}
.rpl.cptn{font-weight:800}
.rpos{font-size:9px;font-weight:800;color:#fff;border-radius:5px;padding:2px 5px;min-width:30px;text-align:center}
.rpos.p1{background:#f2a900}.rpos.p2{background:#2aa9e0}
.rpos.p3{background:#6b7a72}.rpos.p4{background:var(--magenta)}
.rname{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mini{font-style:normal;font-size:9px;font-weight:800;color:#fff;border-radius:50%;
  padding:1px 5px;margin-left:5px}
.mini.c{background:var(--magenta)}.mini.v{background:#7a2c8f}
.rpts{font-weight:800;font-variant-numeric:tabular-nums;min-width:20px;text-align:right}
.rpts::after{content:" pt";font-size:9px;color:var(--muted);font-weight:600}
.pform{font-size:12px;color:var(--amber);font-weight:800;font-variant-numeric:tabular-nums;
  min-width:30px;text-align:right}
.rsum-note{color:var(--muted);font-size:11px;margin-left:auto}
@media(max-width:560px){.rsum-note{display:none}}
@media(max-width:520px){.hide-sm{display:none}}
"""

LEAGUE_JS = """
document.querySelectorAll('.lrow.expandable').forEach(function(row){
  row.addEventListener('click',function(){
    var d=document.getElementById(row.dataset.team);
    if(!d)return;
    var open=d.classList.toggle('open');
    row.classList.toggle('open',open);
  });
});
"""


def _doc(title: str, body: str, css_extra: str = "", js: str = "") -> str:
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(title)}</title><style>{CSS}{css_extra}</style></head>
<body><div class="wrap">{body}</div><script>{js}</script></body></html>"""


def render_expert_watch(intel, *, own_clubs: set[str] | None = None) -> str:
    """A dashboard card summarising free expert-site intel (experts.WeeklyIntel).

    Shows each source's summary + link and a heuristic list of clubs the
    experts are flagging favourably (marking which you already own). Returns
    an empty string when there is nothing usable, so callers can inline it
    unconditionally.
    """
    if intel is None or not getattr(intel, "ok", False):
        return ""
    own_clubs = own_clubs or set()
    chips = "".join(
        f'<span class="xclub{" own" if club in own_clubs else ""}">{_esc(club)}'
        f'{" ✓" if club in own_clubs else ""}</span>'
        for club, _ in intel.target_clubs[:6])
    clubs_row = (f'<div class="xclubs"><span class="muted">Experts flagging: </span>{chips}</div>'
                 if chips else "")
    srcs = ""
    for s in intel.sources:
        if not s.ok or not s.summary:
            continue
        srcs += (f'<div class="xsrc"><a href="{_esc(s.url)}" target="_blank" '
                 f'rel="noopener">{_esc(s.name)}</a>'
                 f'<p>{_esc(s.summary)}</p></div>')
    if not srcs and not clubs_row:
        return ""
    return (f'<div class="card"><h3>🔎 Expert Watch (GW{intel.gw})</h3>'
            f'{clubs_row}{srcs}'
            f'<p class="muted" style="font-size:11px;margin-top:8px">'
            f'Free summaries from Fantasy Football Hub &amp; Fantasy Football Scout · '
            f'club flags are a keyword heuristic — advisory only.</p></div>')


EXPERT_CSS = """
.xclubs{margin:2px 0 12px;line-height:2}
.xclub{display:inline-block;padding:2px 9px;margin:2px 4px 2px 0;border-radius:999px;
  font-size:12px;font-weight:600;background:var(--panel);border:1px solid var(--line)}
.xclub.own{background:#1f7a4d22;border-color:#1f7a4d;color:#1f7a4d}
:root[data-theme="dark"] .xclub.own{color:#5fd39a;border-color:#2e8f61}
.xsrc{margin:10px 0;padding-left:10px;border-left:2px solid var(--line)}
.xsrc a{font-weight:700;font-size:13px}
.xsrc p{margin:4px 0 0;font-size:12.5px;color:var(--muted);line-height:1.5}
"""


ADVICE_CSS = """
.lanote{font-size:12.5px;color:var(--muted);margin:0 0 12px;line-height:1.55}
.lanote b{color:var(--ink)}
.opt{border-top:1px solid var(--line);padding:12px 0;display:grid;
  grid-template-columns:28px 1fr;gap:4px 10px}
.opt:first-child{border-top:0}
.optlist:not(.all) .opt.more{display:none}
.morebtn{margin-top:10px;background:var(--panel);cursor:pointer;font:inherit;font-weight:600;font-size:13px}
.opt .rk{font-weight:800;color:var(--muted);font-variant-numeric:tabular-nums;padding-top:2px}
.opt .mv{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.opt .nums{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:12.5px;color:var(--muted);
  font-variant-numeric:tabular-nums;margin-top:4px}
.opt .nums b{color:var(--ink)}
.pos-v{color:var(--green)!important} .neg-v{color:var(--magenta)!important}
.opt ul{margin:6px 0 0;padding-left:18px;font-size:12.5px;color:var(--muted)}
.opt ul li{margin:3px 0}
.opt.best{background:rgba(0,176,106,.07);border-radius:10px;padding:12px 8px;margin:0 -8px}
.tag{display:inline-block;padding:1px 8px;border-radius:20px;font-size:11px;font-weight:700;
  border:1px solid var(--line);color:var(--ink)}
.tag.tmpl{background:rgba(242,169,0,.16);border-color:rgba(242,169,0,.45)}
.tag.diff{background:rgba(96,120,255,.14);border-color:rgba(96,120,255,.45)}
.tag.warn{background:rgba(233,0,82,.10);border-color:rgba(233,0,82,.35)}
.tag.hit{background:rgba(233,0,82,.16);border-color:rgba(233,0,82,.5)}
.tag.free{background:rgba(0,176,106,.14);border-color:rgba(0,176,106,.45)}
.fxr{display:inline-flex;gap:3px;flex-wrap:wrap;vertical-align:middle}
.fx{font-size:10.5px;font-weight:700;padding:1px 5px;border-radius:4px;color:#fff;white-space:nowrap}
.fx.f1,.fx.f2{background:#1f9d57}.fx.f3{background:#5b6b7b}.fx.f4{background:#d9772b}.fx.f5{background:#c02a4a}
.wcstats{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:12px}
@media(max-width:760px){.wcstats{grid-template-columns:1fr 1fr}}
.wcstats>div{background:var(--bg);border-radius:10px;padding:8px 10px}
.wcstats .k{font-size:10.5px;text-transform:uppercase;letter-spacing:.1em;color:var(--muted);font-weight:700}
.wcstats .v{font-size:18px;font-weight:800;font-variant-numeric:tabular-nums}
.wcchg{display:flex;flex-wrap:wrap;gap:5px;margin:4px 0 10px}
.tblwrap{overflow-x:auto}
.tblwrap td,.tblwrap th{white-space:nowrap}
tr.bench td{color:var(--muted)}
"""

_POS3 = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}


def _fx_run(p, limit: int = 6) -> str:
    """Upcoming fixtures as FDR-coloured chips (UPPER = home, lower = away)."""
    run = getattr(p, "fixture_run", None) or []
    if not run:
        return '<span class="muted">no fixtures</span>'
    chips = []
    for gw, lbl, fdr in run[:limit]:
        team = lbl.split(" ")[0]
        team = team if "(H)" in lbl else team.lower()
        chips.append(f'<span class="fx f{max(1, min(5, fdr))}" '
                     f'title="GW{gw} {_esc(lbl)} · FDR {fdr}">{_esc(team)}</span>')
    return f'<span class="fxr">{"".join(chips)}</span>'


def _own(d, pid: int) -> str:
    o = getattr(d, "ownership", None)
    return f"{o.of(pid):.0%}" if o is not None else "—"


def _own_tag(d, pid: int) -> str:
    o = getattr(d, "ownership", None)
    if o is None:
        return ""
    t, pct = o.tag(pid), f"{o.of(pid):.0%}"
    if t == "template":
        return f'<span class="tag tmpl" title="Popular in Varsical">popular · {pct}</span>'
    if t == "differential":
        return f'<span class="tag diff" title="Few Varsical rivals own">differential · {pct}</span>'
    return f'<span class="tag" title="Varsical ownership">{pct} own</span>'


def _money(cost_delta_m: float) -> str:
    """Bank impact of a £m cost change: −£1.2m spends, +£0.8m frees money."""
    v = -cost_delta_m
    return f"{'+' if v >= 0 else '−'}£{abs(v):.1f}m"


def _price_note(d) -> str:
    if getattr(d, "prices_exact", False):
        return "Budget uses your <b>actual selling prices</b> from FPL."
    return ("Budget is <b>estimated</b>: selling prices assumed equal to current "
            "price (FPL keeps half of any rise, so real sale values can be lower).")


def _ownership_note(d) -> str:
    o = getattr(d, "ownership", None)
    if o is None:
        return ("Varsical ownership <b>not loaded</b> for this build, so "
                "popular/differential tags are missing.")
    return _esc(o.caveat).replace("Incomplete:", "<b>Incomplete:</b>")


def render_transfer_options(d) -> str:
    """Ranked transfer options over the look-ahead."""
    n = len(getattr(d, "lookahead_gws", []) or []) or 1
    opts = getattr(d, "options", []) or []
    head = (f'<h2 class="sec">🔁 Transfer options · look-ahead '
            f'{_esc(d.lookahead_label)}</h2>')
    note = (f'<p class="lanote">One-for-one swaps ranked by <b>net projected points over '
            f'{_esc(d.lookahead_label)}</b> (after any −4 hit), with a small '
            f'penalty per £m spent so the cheaper of two similar moves ranks first. '
            f'{d.free_transfers} free transfer(s), £{d.bank/10:.1f}m in the bank. '
            f'{_price_note(d)} {_ownership_note(d)}</p>')
    if d.free_transfers <= 0 and opts:
        note += ('<p class="srcnote">No free transfers left: every option below '
                 'costs a points hit and is shown net of it. The plan is to hold — '
                 'taking a hit is your call.</p>')
    if getattr(d, "keeper_issue", ""):
        note += f'<p class="srcnote">🧤 {_esc(d.keeper_issue)}</p>'
    if not opts:
        msg = ("No move is worth a −4 hit over the look-ahead — hold."
               if d.free_transfers <= 0 else
               "No move clears the bar over the look-ahead — hold / roll the transfer.")
        return f'{head}<div class="card">{note}<p class="hold">✓ {msg}</p></div>'
    plan = [(m.out.id, m.in_.id) for m in getattr(d, "moves", [])]
    rows = []
    for k, o in enumerate(opts, start=1):
        best = o.hit == 0 and [(m.out.id, m.in_.id) for m in o.moves] == plan
        mv = " ".join(
            f'<span class="pill out">OUT {_esc(m.out.name)}</span>'
            f'<span class="pill in">IN {_esc(m.in_.name)}</span>{_own_tag(d, m.in_.id)}'
            for m in o.moves)
        if best:
            tags = '<span class="tag free">★ recommended</span>'
        elif o.hit:
            tags = f'<span class="tag hit">−{o.hit} pt hit</span>'
        else:
            tags = '<span class="tag free">free</span>'
        if "fixes keeper rule" in o.tags:
            tags += ' <span class="tag warn">fixes keeper rule</span>'
        if "fixes a flag" in o.tags:
            tags += ' <span class="tag warn">fixes a flag</span>'
        net = f' → net <b>{o.net:+.1f}</b>' if o.hit else ""
        swing = ""
        if o.league_swing is not None:
            cls = "pos-v" if o.league_swing >= 0 else "neg-v"
            swing = ('<span title="Gain weighted by how few Varsical rivals own each '
                     'player — what the move gains you on the league table">'
                     f'vs Varsical <b class="{cls}">{o.league_swing:+.1f}</b></span>')
        why = "".join(
            f'<li><b>{_esc(m.out.name)} → {_esc(m.in_.name)}</b> '
            f'({m.out.horizon_proj:.1f} → {m.in_.horizon_proj:.1f} xPts): '
            f'{_esc(m.reason)}. Next: {_fx_run(m.in_)}</li>' for m in o.moves)
        hidden = " more" if k > SHOWN_OPTIONS else ""
        rows.append(
            f'<div class="opt{" best" if best else ""}{hidden}"><div class="rk">#{k}</div>'
            f'<div><div class="mv">{mv} {tags}</div>'
            f'<div class="nums"><span>{n}-GW gain <b class="pos-v">+{o.gain:.1f}</b>{net}</span>'
            f'<span>next GW <b>{o.gain_next:+.1f}</b></span>'
            f'<span>budget <b>{_money(o.cost_delta)}</b> → £{o.bank_after/10:.1f}m ITB</span>'
            f'{swing}</div><ul>{why}</ul></div></div>')
    extra = len(opts) - SHOWN_OPTIONS
    more = ""
    if extra > 0:
        more = (f'<button type="button" class="btn morebtn" data-n="{extra}" '
                f'onclick="var l=this.previousElementSibling,a=l.classList.toggle(\'all\');'
                f'this.textContent=a?\'Show top {SHOWN_OPTIONS} only\':'
                f'\'Show \'+this.dataset.n+\' more\'">Show {extra} more</button>')
    return (f'{head}<div class="card">{note}<div class="optlist">{"".join(rows)}</div>'
            f'{more}</div>')


# With the Wildcard active and a squad entered, mention the draft again only
# if it still beats that squad's XI by this many look-ahead points.
WILDCARD_STILL_GAIN = 1.5


def render_wildcard(d) -> str:
    """Full-squad wildcard draft vs your current team."""
    wc = getattr(d, "wildcard", None)
    head = (f'<h2 class="sec">🃏 Wildcard draft · look-ahead '
            f'{_esc(d.lookahead_label)}</h2>')
    half = "1st" if d.upcoming_gw <= 19 else "2nd"
    used = getattr(d, "wildcard_used", []) or []
    if not d.wildcard_available:
        return (f'<p class="lanote" style="margin-top:24px">🃏 Wildcard already '
                f'played this half (GW{", GW".join(map(str, used))}) — no draft '
                f'until GW20.</p>' if half == "1st" else
                f'<p class="lanote" style="margin-top:24px">🃏 Both wildcards '
                f'played — no draft.</p>')
    if d.wildcard_active:
        # Played: the full draft has done its job. Keep only what is still
        # worth changing while transfers are free, if anything is.
        if wc is None or not wc.ins or wc.gain < WILDCARD_STILL_GAIN:
            return ""
        pills = lambda ps, cls: "".join(  # noqa: E731
            f'<span class="pill {cls}">{_esc(p.name)}</span>' for p in ps)
        return (f'<h2 class="sec">🃏 Wildcard active · GW{d.upcoming_gw}</h2>'
                f'<div class="card"><p class="lanote">Your Wildcard is active, '
                f'so transfers are free until the deadline. Against the squad '
                f'you have entered the model would still make {len(wc.ins)} '
                f'change(s), worth <b>{wc.gain:+.1f}</b> projected points over '
                f'{_esc(d.lookahead_label)}:</p>'
                f'<div class="muted" style="font-size:12px">OUT</div>'
                f'<div class="wcchg">{pills(wc.outs, "out")}</div>'
                f'<div class="muted" style="font-size:12px">IN</div>'
                f'<div class="wcchg">{pills(wc.ins, "in")}</div></div>')
    if wc is None:
        return (f'{head}<div class="card"><p class="muted">Wildcard draft '
                f'unavailable in this build (the optimiser could not solve).</p></div>')
    n = len(d.lookahead_gws) or 1
    chip = (f"Active for GW{d.upcoming_gw}" if d.wildcard_active
            else f"Available ({half} half)")
    xi_ids = {p.id for p in wc.xi}
    cur_ids = {p.id for p in d.current}
    rows = []
    for p in wc.xi + wc.bench:
        badges = " (C)" if p.id == wc.captain.id else ""
        if p.id not in cur_ids:
            badges += ' <span class="tag free">new</span>'
        if p.id not in xi_ids:
            badges += ' <span class="muted">· bench</span>'
        rows.append(
            f'<tr class="{"" if p.id in xi_ids else "bench"}"><td>{_POS3[p.pos]}</td>'
            f'<td>{_esc(p.name)}{badges}</td><td>{_esc(p.team_name)}</td>'
            f'<td class="n">£{p.cost_m:.1f}</td><td class="n">{p.total_points}</td>'
            f'<td class="n">{p.horizon_proj:.1f}</td>'
            f'<td>{_fx_run(p)}</td><td class="n">{_own(d, p.id)}</td></tr>')
    outs = "".join(f'<span class="pill out">{_esc(p.name)}</span>' for p in wc.outs) \
        or '<span class="muted">none</span>'
    ins = "".join(f'<span class="pill in">{_esc(p.name)}</span>' for p in wc.ins) \
        or '<span class="muted">none</span>'
    own_line = ""
    o = getattr(d, "ownership", None)
    if o is not None:
        tmpl = sum(1 for p in wc.squad if o.tag(p.id) == "template")
        diff = [p.name for p in wc.xi if o.tag(p.id) == "differential"]
        own_line = (f'<p class="lanote">Varsical context: <b>{tmpl}</b> popular '
                    f'pick(s) in the 15; XI differentials: '
                    f'<b>{_esc(", ".join(diff)) if diff else "none"}</b>.</p>')
    gcls = "pos-v" if wc.gain >= 0 else "neg-v"
    est = "" if d.prices_exact else " (est.)"
    return (
        f'{head}<div class="card">'
        f'<p class="lanote">The best legal 15 from scratch for <b>{_esc(d.lookahead_label)}</b>: '
        f'2 GK / 5 DEF / 5 MID / 3 FWD, max 3 per club, 3-4-3 XI; the reserve '
        f'keeper is a first-choice keeper or the #2 at the starter\'s club. '
        f'Nobody with an injury or suspension flag is picked, and your squad\'s '
        f'sale value plus bank is spent in full: what the XI cannot use goes '
        f'into a bench of players who start for their clubs. Players you '
        f'already own count at their selling price, so Spend is what FPL will '
        f'show. {_price_note(d)} '
        f'<b>Advisory only:</b> nothing is submitted and no chip is played.</p>'
        f'<div class="wcstats">'
        f'<div><div class="k">XI xPts · {n} GW</div><div class="v">{wc.xi_points:.1f}</div></div>'
        f'<div><div class="k">vs current XI</div><div class="v {gcls}">{wc.gain:+.1f}</div></div>'
        f'<div><div class="k">Spend / budget{est}</div><div class="v">£{wc.cost/10:.1f}m'
        f'<span class="muted" style="font-size:12px"> / £{wc.budget/10:.1f}m</span></div></div>'
        f'<div><div class="k">Wildcard chip</div><div class="v" style="font-size:14px">'
        f'{_esc(chip)}</div></div></div>'
        f'<div class="muted" style="font-size:12px">OUT ({len(wc.outs)})</div>'
        f'<div class="wcchg">{outs}</div>'
        f'<div class="muted" style="font-size:12px">IN ({len(wc.ins)})</div>'
        f'<div class="wcchg">{ins}</div>{own_line}'
        f'<div class="tblwrap"><table><tr><th>Pos</th><th>Player</th><th>Team</th>'
        f'<th class="n">£m</th><th class="n" title="Points scored so far this '
        f'season">Pts</th><th class="n">xPts</th><th>Fixtures</th>'
        f'<th class="n">Varsical</th></tr>{"".join(rows)}</table></div>'
        f'<p class="lanote" style="margin-top:10px">Pts = points scored so far '
        f'this season, to check each pick against his record. XI xPts = best '
        f'3-4-3 over the look-ahead for each squad (captain not doubled). '
        f'Gameweeks further out assume today\'s form and fitness, so they are '
        f'less certain.</p></div>')


def render_freehit(d) -> str:
    """The Free Hit section: the one-week squad for the gameweek the Free Hit
    is planned for (a preview until that week), or active in."""
    fh = next((c for c in (getattr(d, "chip_plan", None) or [])
               if c.chip == "freehit" and c.draft), None)
    if fh is None:
        return ""
    dr, gw = fh.draft, fh.draft.gw
    now = gw == d.upcoming_gw
    xi_ids = {p.id for p in dr.xi}
    cur_ids = {p.id for p in d.current}
    rows = []
    for p in dr.xi + dr.bench:
        badges = ""
        if dr.captain and p.id == dr.captain.id:
            badges = " (C)"
        elif dr.vice and p.id == dr.vice.id:
            badges = " (V)"
        if p.id not in cur_ids:
            badges += ' <span class="tag free">new</span>'
        if p.id not in xi_ids:
            badges += ' <span class="muted">· bench</span>'
        opp = ", ".join(_esc(o) for o in p.gw_opp.get(gw, [])) or "—"
        rows.append(
            f'<tr class="{"" if p.id in xi_ids else "bench"}"><td>{_POS3[p.pos]}</td>'
            f'<td>{_esc(p.name)}{badges}</td><td>{_esc(p.team_name)}</td>'
            f'<td class="n">£{p.cost_m:.1f}</td><td class="n">{p.total_points}</td>'
            f'<td class="n">{p.gw_proj.get(gw, 0.0):.1f}</td>'
            f'<td>{opp}</td><td class="n">{_own(d, p.id)}</td></tr>')
    new = sum(1 for p in dr.squad if p.id not in cur_ids)
    gcls = "pos-v" if dr.gain >= 0 else "neg-v"
    est = "" if d.prices_exact else " (est.)"
    if fh.action == "active":
        title, state = f"active for GW{gw}", "Active"
        lead = (f"Your Free Hit is active for GW{gw}: this is the squad to "
                f"pick before the deadline.")
    elif now:
        title, state = f"GW{gw} (this week)", "Play this week"
        lead = (f"If you play the Free Hit this gameweek, this is the squad "
                f"to pick.")
    else:
        title, state = f"planned for GW{gw}", f"Planned GW{gw}"
        lead = (f"<b>Preview.</b> The Free Hit is pencilled in for GW{gw}; "
                f"this is the squad for that week as things stand today. It "
                f"is rebuilt every time the page updates, so pick it from "
                f"here in the days before the GW{gw} deadline, not now.")
    weeks = " · ".join(
        f'{"<b>" if g == gw else ""}GW{g} {v:+.1f}{"</b>" if g == gw else ""}'
        for g, v in sorted(fh.values.items()))
    weeks = (f'<p class="lanote">Gain over your own best XI, by week: {weeks}. '
             f'It expires after GW{fh.expires_gw}, so a small gain still beats '
             f'not playing it.</p>') if fh.values else ""
    return (
        f'<h2 class="sec">🃏 Free Hit · {title}</h2><div class="card">'
        f'<p class="lanote">{lead} A Free Hit gives you unlimited free '
        f'transfers for <b>one gameweek</b>; afterwards your current 15 come '
        f'back exactly as they are now, so only GW{gw} matters. This is the '
        f'best legal 15 for GW{gw} alone within your squad\'s sale value plus '
        f'bank, with nobody carrying an injury flag: {new} of the 15 are '
        f'players you don\'t own. {_price_note(d)} <b>Advisory only:</b> '
        f'nothing is submitted and no chip is played.</p>'
        f'<div class="wcstats">'
        f'<div><div class="k">XI xPts · GW{gw}</div><div class="v">{dr.xi_points:.1f}</div></div>'
        f'<div><div class="k">vs your XI</div><div class="v {gcls}">'
        f'{fh.values.get(gw, dr.gain):+.1f}</div></div>'
        f'<div><div class="k">Spend / budget{est}</div><div class="v">£{dr.cost/10:.1f}m'
        f'<span class="muted" style="font-size:12px"> / £{dr.budget/10:.1f}m</span></div></div>'
        f'<div><div class="k">Free Hit chip</div><div class="v" style="font-size:14px">'
        f'{_esc(state)}</div></div></div>{weeks}'
        f'<div class="tblwrap"><table><tr><th>Pos</th><th>Player</th><th>Team</th>'
        f'<th class="n">£m</th><th class="n" title="Points scored so far this '
        f'season">Pts</th><th class="n">xPts</th><th>GW{gw}</th>'
        f'<th class="n">Varsical</th></tr>{"".join(rows)}</table></div>'
        f'<p class="lanote" style="margin-top:10px">Pts = points scored so far '
        f'this season; xPts = projected for GW{gw}. XI xPts include the captain '
        f'doubled, for both squads. The bench is cheap on purpose: it only '
        f'plays if a starter doesn\'t.</p></div>')


CHIP_CSS = """
.chiprow .cv .how{display:block;margin-top:3px;color:var(--ink)}
.chiprow{padding:8px 0;border-bottom:1px solid var(--line);font-size:13px}
.chiprow:last-of-type{border-bottom:0}
.chiprow .cn{font-weight:800}
.chiprow .cv{color:var(--muted);font-size:12.5px;line-height:1.5}
.chiprow .cv b{color:var(--ink)}
.chipgrid{border-collapse:separate;border-spacing:2px;width:100%;margin-top:10px;font-size:12px}
.chipgrid th{font-size:10.5px;font-weight:700;color:var(--muted);text-align:center;
  padding:2px;border:0;letter-spacing:0;text-transform:none;white-space:nowrap}
.chipgrid th.rl{text-align:left}
.chipgrid td{text-align:center;padding:5px 2px;border:0;border-radius:4px;
  font-variant-numeric:tabular-nums;color:var(--ink);cursor:default}
.chipgrid td.rl{text-align:left;font-weight:700;padding-left:0;white-space:nowrap}
.chipgrid td.pl{outline:2px solid var(--green);outline-offset:-2px;font-weight:800}
.chipgrid td.na{color:var(--muted)}
.chipgrid .wk{display:block;font-size:9.5px;font-weight:700;color:var(--muted)}
"""


def _cell_bg(v: float, lo: float, hi: float) -> str:
    """Sequential single hue (brand green), light->dark by magnitude within the
    chip's own row (each chip has its own scale)."""
    t = 0.0 if hi <= lo else (v - lo) / (hi - lo)
    return f"background:rgba(0,176,106,{0.08 + 0.47 * t:.2f})"


# What to do on the FPL site once a chip is this gameweek's play.
_CHIP_HOW = {
    "wildcard": "On the FPL Transfers page press Play Wildcard, then make the "
                "swaps in the Wildcard draft further down this page.",
    "freehit": "On the FPL Transfers page press Play Free Hit, then pick the "
               "squad in the Free Hit section further down this page. It lasts "
               "this gameweek only: your current 15 come back afterwards.",
    "3xc": "On the FPL Pick Team page press Triple Captain; the captain shown "
           "above then scores three times instead of twice.",
    "bboost": "On the FPL Pick Team page press Bench Boost; your four bench "
              "players' points count this gameweek too.",
}


def _chip_verdict(c, upcoming_gw: int, plans=()) -> str:
    txt = _chip_advice(c, upcoming_gw, plans)
    if c.action in ("play", "either"):
        txt += f'<br><span class="how">How: {_CHIP_HOW[c.chip]}</span>'
    elif c.action == "wait" and c.chip == "freehit" and c.draft:
        txt += " The squad for it is in the Free Hit section below."
    return txt


def _chip_advice(c, upcoming_gw: int, plans=()) -> str:
    """One line of advice per chip, from ``ChipPlan.action``. Near its expiry a
    chip always gets a week — an unplayed chip is worth nothing."""
    if not c.available:
        when = ", GW".join(map(str, c.used)) or "?"
        back = " — a new one from GW20" if upcoming_gw <= 19 else ""
        return f"Played (GW{when}){back}."
    if c.action == "active":
        more = {"wildcard": " Transfers are free until the deadline.",
                "freehit": " Pick the squad in the Free Hit section below; "
                           "your own 15 come back next gameweek."}.get(c.chip, "")
        return (f"<b>Active for GW{upcoming_gw}</b> — no other chip can be "
                f"played this gameweek.{more}")
    if c.used and upcoming_gw in c.used:
        return f"<b>Active for GW{upcoming_gw}</b>."
    if c.best_gw is None:
        return "Couldn't value it this build."

    def wk(g):
        return f"GW{g} (+{c.values[g]:.1f})"
    # Weeks the other chips are planned for: not on offer as an alternative.
    taken = {o.planned_gw for o in plans if o is not c and o.planned_gw}
    act, alt = c.action, c.alt_gw(taken)
    wc = next((o for o in plans if o.chip == "wildcard" and o.planned_gw), None)
    through = (f" through GW{c.credit_end}" if c.chip == "wildcard"
               and c.credit_end else "")
    cost = c.delay_cost
    delay = (f" Each week you wait costs about {cost:.0f} of that."
             if c.chip == "wildcard" and cost and cost > 0 else "")
    if act == "lost":
        return (f"<b>No gameweek left for it</b>: more chips than gameweeks "
                f"before it expires after GW{c.expires_gw}.")
    if act == "play":
        txt = (f"<b>Play it this week</b>: +{c.values[upcoming_gw]:.1f}"
               f"{through}.{delay}")
        if c.closing and c.chip != "wildcard" and (c.spare_weeks or 0) <= 0:
            txt += " No spare week left: every remaining gameweek needs a chip."
        return txt
    if act == "either" and alt is None:
        return f"<b>Play it this week</b>: +{c.values[upcoming_gw]:.1f}."
    if act == "either":
        return (f"<b>Play it this week or in GW{alt}</b>: +{c.values[upcoming_gw]:.1f} "
                f"now, +{c.values[alt]:.1f} then. It expires after "
                f"GW{c.expires_gw} — don't let it lapse.")
    if act == "wait":
        txt = f"<b>Play it in {wk(c.planned_gw)}</b>{through}."
        wc_gain = (wc.weekly.get(wc.planned_gw, {}).get(c.planned_gw, 0.0)
                   if wc and wc.planned_gw < c.planned_gw else 0.0)
        if c.chip == "freehit" and wc_gain > 0.5:
            # A wildcard still to be entered will have improved the squad by
            # then, so the Free Hit adds less than its value against today's.
            net = c.values[c.planned_gw] - wc_gain
            txt += (f" That is against today's squad; on top of the "
                    f"wildcarded one it adds about +{max(net, 0):.0f}.")
        elif c.planned_gw != c.best_gw and c.best_gw in taken:
            other = next(o.label for o in plans if o is not c
                         and o.planned_gw == c.best_gw)
            txt += f" Its best week, {wk(c.best_gw)}, goes to the {other}."
        elif c.planned_gw != c.best_gw:
            txt += (f" {wk(c.best_gw)} scores about the same; going earlier "
                    f"keeps a spare week in hand.")
        elif not c.clear and alt is not None:
            txt += f" GW{alt} is close (+{c.values[alt]:.1f})."
        return txt
    # 'hold': no week stands out and the expiry is beyond the scan.
    if c.chip == "wildcard" and c.best_gw == upcoming_gw:
        return (f"Worth +{c.values[upcoming_gw]:.1f}{through} if played now."
                f"{delay} It doesn't expire until GW{c.expires_gw}: hold it "
                f"unless you want the rebuild now.")
    ru = (f"; GW{c.runner_up_gw} close (+{c.values[c.runner_up_gw]:.1f})"
          if c.runner_up_gw else "")
    return f"<b>No clear week yet</b> — best {wk(c.best_gw)}{ru}. Hold."


def render_chip_calendar(d) -> str:
    """Chip value by gameweek (projection-based) + per-chip verdicts."""
    plans = getattr(d, "chip_plan", None) or []
    if not plans:
        return ""
    gws = sorted({g for c in plans for g in c.values})
    dgw, bgw = set(getattr(d, "dgw_gws", [])), set(getattr(d, "bgw_gws", []))
    rows, verdicts = [], []
    for c in plans:
        extra = []
        if c.available and c.action != "active" \
                and c.gws_left is not None and c.gws_left <= 4:
            extra.append(f"⏳ expires after GW{c.expires_gw} — {c.gws_left} GW(s) left")
        if c.rivals_total:
            extra.append(f"{c.rivals_used}/{c.rivals_total} Varsical rivals have played it")
        verdicts.append(
            f'<div class="chiprow"><span class="cn">{_esc(c.label)}</span> '
            f'<div class="cv">{_chip_verdict(c, d.upcoming_gw, plans)}'
            f'{"<br>" + " · ".join(_esc(e) for e in extra) if extra else ""}</div></div>')
        vals = list(c.values.values())
        lo, hi = (min(vals), max(vals)) if vals else (0, 0)
        cells = []
        for g in gws:
            if g not in c.values:
                cells.append('<td class="na">—</td>')
                continue
            if c.action == "active":
                # Its "gain" stops meaning anything once the squad is entered.
                cells.append('<td class="pl" title="Active this gameweek">★</td>')
                continue
            v = c.values[g]
            pl = " pl" if g == c.planned_gw else ""
            tip = f"{c.label} in GW{g}: +{v:.1f} pts vs your current squad"
            if g == c.planned_gw:
                tip += " (planned week)"
            cells.append(f'<td class="{pl.strip()}" style="{_cell_bg(v, lo, hi)}" '
                         f'title="{_esc(tip)}">{"★" if pl else ""}{v:.0f}</td>')
        rows.append(f'<tr><td class="rl">{_esc(c.label)}</td>{"".join(cells)}</tr>')

    def head(g):
        tag = "DGW" if g in dgw else "BGW" if g in bgw else ""
        return f'<th>GW{g}<span class="wk">{tag or "&nbsp;"}</span></th>'
    # Near expiry, one line with the whole schedule (each chip's own verdict
    # follows): which chip goes in which of the remaining gameweeks.
    schedule = ""
    live = [c for c in plans if c.action and c.closing]
    if live and gws:
        by_gw = {c.planned_gw: c.label for c in live if c.planned_gw}
        cells_ = " · ".join(f"GW{g} <b>{_esc(by_gw[g])}</b>" if g in by_gw
                            else f"GW{g} —" for g in gws)
        schedule = (f'<p style="margin:0 0 10px"><b>Plan before they expire '
                    f'(after GW{live[0].expires_gw}):</b> {cells_}</p>')
    wc_end = next((f"GW{c.credit_end}" for c in plans
                   if c.chip == "wildcard" and c.credit_end), "a common end week")
    grid = (f'<div class="tblwrap"><table class="chipgrid"><tr><th class="rl">'
            f'pts gained</th>{"".join(head(g) for g in gws)}</tr>'
            f'{"".join(rows)}</table></div>') if gws else ""
    return (
        f'<div class="card"><h3>🃏 Chip calendar</h3>{schedule}{"".join(verdicts)}{grid}'
        f'<p class="lanote" style="margin:10px 0 0">Projected points each chip adds '
        f'if played in that week, vs your current 15 (no other transfers). Free '
        f'Hit = best one-week squad; Wildcard = every week from playing it to '
        f'{wc_end}, so waiting shows as a lower number; Bench Boost = your bench; '
        f'Triple Captain = the extra captain score. Shading is per chip; ★ = '
        f'planned week (one chip per gameweek, chosen together for the highest '
        f'total). These are model projections, which have not been shown to '
        f'beat an average manager — read them as a ranking of weeks, not as '
        f'points you will get. Advisory only — no chip is played for you.</p></div>')


def render_dashboard_html(d, headlines: list[Headline] | None = None,
                          full_document: bool = True, expert_intel=None,
                          formation_rec=None, chip_rec=None,
                          chips_available=None) -> str:
    """Previous-GW tracker + upcoming-GW recommendation + transfer plan."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lg = (f"{d.league_name} #{d.league_rank}" if d.league_rank else "—")
    orank = f"{d.overall_rank:,}" if d.overall_rank else "—"
    last = d.last_gw

    # transfer plan
    done = "".join(
        f'<div class="move done"><span class="pill ok">✓ DONE</span>'
        f'<span class="pill out">OUT {_esc(o.name)}</span>'
        f'<span class="pill in">IN {_esc(i.name)}</span></div>'
        for o, i in getattr(d, "done", []))
    src = getattr(d, "squad_source", "") or ""
    if src.startswith("snapshot"):
        when = src.split(" ", 1)[1][:16].replace("T", " ")
        note = ('<p class="srcnote">📦 Squad as of <b>' + _esc(when) + ' UTC</b> '
                '(saved by the last local run — this build had no FPL login, so '
                'transfers made since then are not shown).</p>')
    elif src == "picks":
        note = ('<p class="srcnote">⚠️ Squad as entered at the <b>last deadline</b> '
                '— transfers made since then are not visible to this build.</p>')
    else:
        note = ""
    if d.moves:
        rows = "".join(
            f'<div class="move"><span class="pill out">OUT {_esc(m.out.name)}</span>'
            f'<span class="pill in">IN {_esc(m.in_.name)}</span>'
            f'<span class="gain" title="projected points over {_esc(d.lookahead_label)}">'
            f'+{m.gain:.1f}</span>'
            f'<div style="flex-basis:100%;font-size:12px;color:var(--muted)">'
            f'{_esc(m.reason)} · budget {_money(m.cost_delta)}</div></div>'
            for m in d.moves)
        transfers = (note + done + rows
                     + f'<p class="lanote" style="margin:8px 0 0">Gain = projected '
                       f'points over {_esc(d.lookahead_label)}. Alternatives '
                       + ('and a wildcard draft '
                          if d.wildcard_available and not d.wildcard_active else '')
                       + 'further down.</p>')
    elif done:
        transfers = note + done + ('<p class="hold">✓ Transfer made — hold. Any further '
                            'move costs a −4 hit; options are listed below if you '
                            'want one.</p>')
    else:
        transfers = note + '<p class="hold">✓ No transfer needed — hold your team.</p>'

    options_html = render_transfer_options(d)
    wildcard_html = render_freehit(d) + render_wildcard(d)
    histrows = "".join(
        f'<tr><td class="n">{h.gw}</td><td class="n">{h.points}</td>'
        f'<td>{_esc(h.captain)}</td><td class="n">{h.bench_points}</td>'
        f'<td class="n">{h.transfers}{"(-"+str(h.transfer_cost)+")" if h.transfer_cost else ""}</td>'
        f'<td class="n">{(f"{h.overall_rank:,}" if h.overall_rank else "—")}</td>'
        f'<td>{_esc(h.chip or "")}</td></tr>'
        for h in reversed(d.history))
    cap = (f'<b>{_esc(d.captain.name)}</b> ({_esc(d.captain.team_name)}) '
           f'· {d.captain.projected:.1f} proj' if d.captain else "—")
    vice = f'{_esc(d.vice.name)}' if d.vice else "—"
    news_html = (f'<div class="card"><h3>Team news</h3>{_news(headlines)}</div>'
                 if headlines else "")
    own_clubs = {p.team_name for p in d.current} if getattr(d, "current", None) else set()
    expert_html = render_expert_watch(expert_intel, own_clubs=own_clubs)
    fcard = render_formation_card(formation_rec)
    # Projection-based chip calendar; the calendar-only card is the fallback.
    ccard = (render_chip_calendar(d)
             or render_chip_card(chip_rec, chips_available=chips_available))
    strategy_html = f'<div class="grid2">{fcard}{ccard}</div>' if (fcard or ccard) else ""
    nav = ('<div class="btnrow"><a class="btn" href="./live.html">▶ Live scores</a>'
           '<a class="btn" href="./league.html">🏆 Varsical league</a></div>'
           if full_document else "")

    body = f"""
    <header class="hero">
      <div>
        <div class="gw">Gameweek {d.upcoming_gw} · Plan</div>
        <h1>{_esc(d.entry_name or 'My Team')}</h1>
        <div class="sub">{_esc(d.manager)} · updated {now}</div>
      </div>
      <div class="countdown">
        <div class="big tnum" id="cd" data-deadline="{_esc(d.deadline)}">—</div>
        <div class="lbl">to GW{d.upcoming_gw} deadline</div>
      </div>
    </header>
    <section class="stats">
      <div class="stat"><div class="k">Last GW</div><div class="v tnum">{last.points if last else '—'}</div></div>
      <div class="stat"><div class="k">Overall rank</div><div class="v tnum">{orank}</div></div>
      <div class="stat"><div class="k">Varsical</div><div class="v tnum">{('#'+str(d.league_rank)) if d.league_rank else '—'}</div></div>
      <div class="stat"><div class="k">In the bank</div><div class="v tnum">£{d.bank/10:.1f}m</div></div>
    </section>
    {nav}
    <div class="grid2">
      <div class="card"><h3>⭐ Recommended captain</h3>
        <p style="font-size:18px;margin:.2em 0">{cap}</p>
        <p class="muted">Vice: {vice}</p></div>
      <div class="card"><h3>🔁 Transfer plan (GW{d.upcoming_gw})</h3>{transfers}</div>
    </div>
    {strategy_html}
    {expert_html}
    {news_html}
    {options_html}
    {wildcard_html}
    <h2 class="sec">📅 Previous gameweeks</h2>
    <div class="card" style="overflow-x:auto">
      <table><tr><th class="n">GW</th><th class="n">Pts</th><th>Captain</th>
      <th class="n">Bench</th><th class="n">Transfers</th><th class="n">OR</th><th>Chip</th></tr>
      {histrows}</table></div>
    <footer><div>Built by the FPL Agent · <a href="https://github.com/Baldozz/fpl-agent">source</a></div>
    <div class="disc">Advisory only — the agent never submits transfers or plays chips;
    enter any change yourself on the FPL site. Transfer and wildcard advice use projected
    points over {_esc(d.lookahead_label)}{'' if d.prices_exact else ', with current price as an estimated sell price'}.</div></footer>"""
    if not full_document:
        return body
    return _doc(f"FPL Plan — GW{d.upcoming_gw}", body,
                DASH_CSS + EXPERT_CSS + PLANNED_CSS + ADVICE_CSS + CHIP_CSS, JS)


MY_ENTRY_ID = 8799067


def _formation_of(team) -> str:
    if not team:
        return "—"
    c = {2: 0, 3: 0, 4: 0}
    for p in team.xi:
        if p.pos in c:
            c[p.pos] += 1
    return f"{c[2]}-{c[3]}-{c[4]}"


def _rival_squad(team, players: dict | None) -> str:
    """Expanded view of one rival's team: XI grouped by position + bench.

    Each player shows live GW points and (when we have projections) the
    forward-looking projected score that feeds the squad-power rating.
    """
    def chip(p, bench=False):
        form = ""
        if players and p.element in players:
            form = (f'<span class="pform tnum">{players[p.element].form:.1f}</span>')
        role = (' cptn' if p.is_captain else ' vcptn' if p.is_vice else '')
        badge = ('<i class="mini c">C</i>' if p.is_captain
                 else '<i class="mini v">V</i>' if p.is_vice else '')
        live = p.points * (p.multiplier or 1) if not bench else p.points
        return (f'<div class="rpl{role}">'
                f'<span class="rpos p{p.pos}">{POS_ABBR[p.pos]}</span>'
                f'<span class="rname">{_esc(p.name)}{badge}</span>'
                f'<span class="rpts tnum">{live}</span>{form}</div>')
    xi = "".join(chip(p) for pos, _ in POS_ROWS
                 for p in sorted([q for q in team.xi if q.pos == pos],
                                 key=lambda z: -z.net_points))
    bench = "".join(chip(p, bench=True) for p in team.bench)
    summary = ""
    if players:
        xi_proj = sum(players[p.element].projected
                      for p in team.xi if p.element in players)
        xi_form = sum(players[p.element].form
                      for p in team.xi if p.element in players)
        summary = (f'<div class="rsum">'
                   f'<span>Squad power <b class="tnum">{xi_proj:.0f}</b></span>'
                   f'<span>XI form <b class="tnum">{xi_form:.0f}</b></span>'
                   f'<span class="rsum-note">numbers after each player = live GW pts · '
                   f'<span style="color:var(--amber)">form</span></span></div>')
    return (f'{summary}<div class="rgrid">'
            f'<div class="rcol"><div class="rhd">Starting XI</div>{xi}</div>'
            f'<div class="rcol"><div class="rhd">Bench</div>{bench}</div></div>')


def _chip_cells(row, gw: int) -> str:
    """One cell per chip: the gameweek it was played in, or a dash if unused.

    A chip played THIS gameweek is highlighted — that's the one that changes how
    to read a rival's live score (bench boost/triple captain inflate it, free
    hit/wildcard mean the squad is a one-off).
    """
    from .league import CHIP_LABELS
    out = ""
    for chip in CHIP_LABELS:
        gws = (row.chips or {}).get(chip, [])
        if not gws:
            out += '<td class="chip-c"><span class="muted">–</span></td>'
            continue
        out += ('<td class="chip-c">' + "".join(
            f'<span class="chipgw{" live" if g == gw else ""}">{g}</span>'
            if g <= gw else
            # Activated for a gameweek that hasn't started: only known for
            # the user's own team (FPL publishes chips after the deadline).
            f'<span class="chipgw next" title="Activated for GW{g} — public '
            f'after the deadline">{g}</span>'
            for g in gws) + '</td>')
    return out


def render_league_html(league, full_document: bool = True,
                       players: dict | None = None) -> str:
    """Varsical standings + squad-power rating + expandable rival squads."""
    rows_sorted = league.rows
    max_power = max((r.power for r in league.rows), default=0.0) or 1.0
    scored = [r for r in league.rows if r.power_rank]

    # Insight strip: strongest squad, biggest riser, your own standing.
    insight = ""
    if scored:
        strongest = min(scored, key=lambda r: r.power_rank)
        riser = max(scored, key=lambda r: r.power_delta)
        me = next((r for r in scored if r.entry_id == MY_ENTRY_ID), None)
        cards = [
            ('💪 Strongest squad', _esc(strongest.entry_name),
             f'power {strongest.power:.0f} · table #{strongest.rank}'),
        ]
        if riser.power_delta > 0:
            cards.append(('📈 Squad punching above table', _esc(riser.entry_name),
                          f'table #{riser.rank} but squad #{riser.power_rank}'))
        if me:
            verdict = ('squad stronger than rank' if me.power_delta > 0
                       else 'over-performing squad' if me.power_delta < 0
                       else 'squad matches rank')
            cards.append(('🎯 Your squad power',
                          f'#{me.power_rank} of {len(scored)}',
                          f'power {me.power:.0f} · {verdict}'))
        insight = ('<div class="insight">' + "".join(
            f'<div class="ins"><div class="ik">{k}</div>'
            f'<div class="iv">{v}</div><div class="im">{m}</div></div>'
            for k, v, m in cards) + '</div>')

    rows = ""
    for r in rows_sorted:
        cap = r.team.captain.name if (r.team and r.team.captain) else "—"
        chip = (r.team.active_chip if r.team and r.team.active_chip else "")
        me = ' me' if r.entry_id == MY_ENTRY_ID else ""
        mv = {"▲": "mv-up", "▼": "mv-dn", "=": "mv-eq"}[r.movement]
        pw = (r.power / max_power * 100) if r.power else 0
        prank = (f'<span class="prank">#{r.power_rank}</span>' if r.power_rank else "")
        power_cell = (
            f'<div class="pwrap"><div class="pbar"><span style="width:{pw:.0f}%"></span></div>'
            f'<span class="pval tnum">{r.power:.0f}</span>{prank}</div>'
            if r.power else '<span class="muted">—</span>')
        expandable = ' expandable' if r.team else ''
        rows += (
            f'<tr class="lrow{me}{expandable}" data-team="t{r.entry_id}">'
            f'<td class="n">{r.rank}</td>'
            f'<td class="{mv}">{r.movement}</td>'
            f'<td class="mgr"><span class="caret">▸</span>'
            f'<span><b>{_esc(r.entry_name)}</b><br>'
            f'<span class="muted" style="font-size:12px">{_esc(r.manager)}</span></span></td>'
            f'<td>{_esc(cap)}</td><td class="hide-sm">{_esc(_formation_of(r.team))}</td>'
            f'{_chip_cells(r, league.gw)}'
            f'<td class="n">{r.gw_points}</td><td class="n"><b>{r.total}</b></td>'
            f'<td>{power_cell}</td></tr>')
        if r.team:
            rows += (f'<tr class="detail" id="t{r.entry_id}"><td colspan="12">'
                     f'{_rival_squad(r.team, players)}</td></tr>')

    nav = ('<div class="btnrow"><a class="btn" href="./index.html">← Dashboard</a>'
           '<a class="btn" href="./live.html">▶ My live team</a></div>'
           if full_document else "")
    body = f"""
    <header class="hero"><div>
      <div class="gw">Gameweek {league.gw} · League</div>
      <h1>{_esc(league.name)}</h1>
      <div class="sub">{len(league.rows)} managers · live scores + squad-power rating</div>
    </div></header>
    {nav}
    {insight}
    <p class="muted" style="margin:14px 0 6px;font-size:13px">
      <b>Squad Power</b> rates each manager's current 15 by projected points
      (form × fixtures × availability, bench counted at 15%) — a live read on who
      has the strongest team, independent of points banked.
      <b>WC/FH/BB/TC</b> show the gameweek each manager played their Wildcard,
      Free Hit, Bench Boost or Triple Captain (one of each per half-season);
      a highlighted number means it's active THIS gameweek, a dashed one is
      activated for the NEXT gameweek (known for your own team only — FPL
      publishes everyone else's chips after the deadline).
      <b>Tap any row</b> to see that manager's full squad.</p>
    <div class="card" style="overflow-x:auto;padding:6px 8px">
      <table class="ltable"><thead><tr><th class="n">#</th><th></th><th>Team / Manager</th>
      <th>Captain</th><th class="hide-sm">Form.</th>
      <th class="chip-c" title="Wildcard">WC</th>
      <th class="chip-c" title="Free Hit">FH</th>
      <th class="chip-c" title="Bench Boost">BB</th>
      <th class="chip-c" title="Triple Captain">TC</th>
      <th class="n">GW</th>
      <th class="n">Total</th><th>Squad Power</th></tr></thead><tbody>{rows}</tbody></table></div>
    <footer><div>Live from the FPL API · <a href="https://github.com/Baldozz/fpl-agent">source</a></div>
    <div class="disc">Squad Power is a model projection, not FPL's own score;
      it updates each time the agent runs.</div></footer>"""
    if not full_document:
        return body
    return _doc(f"{league.name} — GW{league.gw}", body, DASH_CSS + LEAGUE_CSS, LEAGUE_JS)


def render_live_html(team, gw: int, deadline: str,
                     headlines: list[Headline], full_document: bool = True,
                     available_gws: list[int] | None = None,
                     embed: bool = False) -> str:
    """Render the manager's ACTUAL team with LIVE gameweek scores (FPL layout).

    ``embed=True`` returns just the inner content (no page chrome / own dropdown)
    for composing into the unified single-page site.
    """
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    def line(pos):
        cards = "".join(_live_card(p)
                        for p in sorted([q for q in team.xi if q.pos == pos],
                                        key=lambda z: -z.net_points))
        return f'<div class="frow">{cards}</div>'
    pitch = f'<div class="fpitch">{"".join(line(pos) for pos,_ in POS_ROWS)}</div>'
    bench = "".join(_live_card(p) for p in team.bench)
    played = sum(1 for p in team.xi if p.started_fixture)
    chip = f' · chip: {team.active_chip}' if team.active_chip else ""
    rank = f"{team.overall_rank:,}" if team.overall_rank else "—"

    gwsel = ""
    if available_gws and not embed:
        opts = "".join(
            f'<option value="live-gw{g}.html"{" selected" if g == gw else ""}>'
            f'Gameweek {g}</option>' for g in available_gws)
        gwsel = (f'<div class="gwbar"><label for="gw">View gameweek:</label>'
                 f'<select id="gw" class="gwsel" '
                 f'onchange="if(this.value)location.href=this.value">{opts}</select>'
                 f'<a class="btn" href="./index.html">Dashboard</a>'
                 f'<a class="btn" href="./league.html">League</a></div>')

    content = f"""
    <header class="hero">
      <div>
        <div class="gw">Gameweek {gw} · Points</div>
        <h1>{_esc(team.entry_name or 'My Team')}</h1>
        <div class="sub">{_esc(team.manager_name)} · updated {now}{chip}</div>
      </div>
      <div class="countdown">
        <div class="big tnum">{team.total_points}</div>
        <div class="lbl">GW{gw} points</div>
      </div>
    </header>
    {gwsel}

    <section class="stats">
      <div class="stat"><div class="k">GW points</div>
        <div class="v tnum">{team.total_points}</div></div>
      <div class="stat"><div class="k">On bench</div>
        <div class="v tnum">{team.bench_points}</div></div>
      <div class="stat"><div class="k">Overall rank</div>
        <div class="v tnum">{rank}</div></div>
      <div class="stat"><div class="k">XI played</div>
        <div class="v tnum">{played}/11</div></div>
    </section>

    <div class="captain">
      <span class="arm c">C</span>
      <div class="txt">
        <div class="role">Captain (×{team.captain.multiplier if team.captain else 2})</div>
        <div class="who">{_esc(team.captain.name) if team.captain else '—'}
          <span class="muted tnum" style="font-size:15px">
          {(team.captain.net_points if team.captain else 0)} pts live</span></div>
      </div>
      <div class="vice">Vice<br><b>{_esc(team.vice.name) if team.vice else '—'}</b></div>
    </div>

    <h2 class="sec">Starting XI — live points</h2>
    {pitch}
    <h2 class="sec">Bench</h2>
    <div class="benchbar">{bench}</div>
"""
    if headlines:
        content += ('<h2 class="sec">Team news — live from X &amp; RSS</h2>'
                    + _news(headlines))
    content += """
    <footer>
      <div>Live from the FPL API · <a
        href="https://github.com/Baldozz/fpl-agent">source on GitHub</a></div>
      <div class="disc">Live scores update as matches are played; provisional
        until the gameweek is finalised (bonus points, auto-subs).</div>
    </footer>"""
    if embed:
        return content
    css_extra = LIVE_CSS + DASH_CSS
    body = f'<div class="wrap">{content}</div>'
    if not full_document:
        return f"<style>{CSS}{css_extra}</style>{body}"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FPL Live — GW{gw} · {_esc(team.entry_name or 'My Team')}</title>
<style>{CSS}{css_extra}</style>
</head>
<body>
{body}
</body>
</html>"""


SITE_CSS = """
/* Modern sticky app bar with segmented tab control */
.topbar{position:sticky;top:0;z-index:20;
  background:color-mix(in srgb,var(--bg) 82%,transparent);
  backdrop-filter:saturate(1.4) blur(12px);-webkit-backdrop-filter:saturate(1.4) blur(12px);
  border-bottom:1px solid var(--line)}
.topbar-in{max-width:1040px;margin:0 auto;padding:10px 20px;display:flex;
  align-items:center;gap:14px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:9px;font-weight:900;letter-spacing:-.02em;font-size:16px}
.brand .dot{width:26px;height:26px;border-radius:8px;display:grid;place-items:center;
  background:linear-gradient(135deg,var(--green),var(--pitch2));color:#fff;font-size:14px;
  box-shadow:0 3px 8px rgba(0,176,106,.4)}
.refresh{font:inherit;font-size:12px;font-weight:700;cursor:pointer;
  border:1px solid var(--line);background:var(--panel);color:inherit;
  border-radius:10px;padding:7px 11px;display:flex;align-items:center;gap:4px}
.refresh:hover{border-color:var(--green)}
.refresh:disabled{opacity:.6;cursor:wait}
.refresh.spin .ico{display:inline-block;animation:rspin 1s linear infinite}
@keyframes rspin{to{transform:rotate(360deg)}}
.stamp{font-size:11px;font-weight:600}
.rov{position:fixed;inset:0;z-index:50;display:grid;place-items:center;
  background:color-mix(in srgb,var(--bg) 60%,transparent);backdrop-filter:blur(3px)}
.rbox{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px 22px;
  display:flex;align-items:center;gap:12px;box-shadow:0 10px 30px rgba(0,0,0,.18)}
.rspin{width:20px;height:20px;border-radius:50%;border:3px solid var(--line);
  border-top-color:var(--green);animation:rspin .8s linear infinite}
.toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);z-index:60;
  max-width:min(92vw,560px);background:var(--green);color:#fff;font-weight:700;font-size:13px;
  padding:10px 16px;border-radius:12px;box-shadow:0 8px 24px rgba(0,0,0,.2);transition:opacity .4s}
.toast.err{background:var(--magenta)}
.toast.gone{opacity:0;pointer-events:none}
.tabs{display:flex;gap:3px;margin-left:auto;background:var(--panel);
  border:1px solid var(--line);border-radius:12px;padding:3px}
.tab{padding:8px 16px;font:inherit;font-weight:700;cursor:pointer;border:none;
  background:none;color:var(--muted);border-radius:9px;font-size:14px;transition:all .14s}
.tab:hover{color:var(--ink)}
.tab.active{color:#fff;background:linear-gradient(135deg,var(--green),var(--pitch2));
  box-shadow:0 2px 8px rgba(0,176,106,.35)}
@media(max-width:560px){.tabs{width:100%;margin-left:0}.tab{flex:1;text-align:center;padding:8px 6px}
  .tab .lbl{display:none}}
.pane{display:none} .pane.active{display:block;animation:fade .25s ease}
@keyframes fade{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.gwpane{display:none} .gwpane.active{display:block}
.pane>.hero:first-child{margin-top:4px}
/* Softer, more modern cards + stat tiles across the whole site */
.card{box-shadow:0 1px 2px rgba(0,0,0,.04),0 8px 24px -18px rgba(0,0,0,.5)}
.stat{box-shadow:0 1px 2px rgba(0,0,0,.04),0 8px 24px -18px rgba(0,0,0,.5);
  transition:transform .12s}
.stat:hover{transform:translateY(-2px)}
header.hero{box-shadow:0 12px 34px -14px rgba(0,0,0,.5)}
"""

SITE_JS = """
var rbtn=document.getElementById('refreshBtn');
function toast(msg,err){
  var t=document.createElement('div');t.className='toast'+(err?' err':'');t.textContent=msg;
  document.body.appendChild(t);setTimeout(function(){t.classList.add('gone');},err?9000:5000);
}
(function(){try{var m=sessionStorage.getItem('fplRefreshed');
  if(m){sessionStorage.removeItem('fplRefreshed');toast(m);}}catch(e){}})();
// Only a local --serve run can rebuild; on a static host (Pages) POST /refresh
// would 405 and an auto-retry would loop, so gate everything on localhost.
function servedLocally(){
  return (location.protocol==='http:'||location.protocol==='https:')
    && (location.hostname==='localhost'||location.hostname==='127.0.0.1');
}
function doRefresh(auto){
  if(!servedLocally()){
    if(!auto)alert('Refresh fetches new data via the local server. Run: python3 -m fpl_agent --serve  then open http://localhost:8765');
    return;
  }
  var ov=document.createElement('div');ov.className='rov';
  ov.innerHTML='<div class="rbox"><div class="rspin"></div><b>'
    +(auto?'Data was out of date — refreshing…':'Fetching latest FPL data…')
    +'</b><span id="rsec" class="muted">0s</span></div>';
  document.body.appendChild(ov);
  var t0=Date.now(),tick=setInterval(function(){
    var e=document.getElementById('rsec');if(e)e.textContent=Math.round((Date.now()-t0)/1000)+'s';},500);
  if(rbtn){rbtn.disabled=true;rbtn.classList.add('spin');}
  fetch('refresh',{method:'POST',cache:'no-store'}).then(function(r){return r.json();})
    .then(function(j){
      clearInterval(tick);ov.remove();
      if(rbtn){rbtn.disabled=false;rbtn.classList.remove('spin');}
      if(!j.ok){toast('Refresh failed: '+(j.log||'').slice(-300),true);return;}
      var sum=(j.log||'').split('\\n').filter(function(l){return l.indexOf('Unified site')===0;})[0]||'';
      try{sessionStorage.setItem('fplRefreshed',(auto?'✓ Auto-refreshed ':'✓ Refreshed ')
        +new Date().toLocaleTimeString().slice(0,5)+(sum?' — '+sum.replace('Unified site: ',''):''));}catch(e){}
      location.reload();
    })
    .catch(function(){clearInterval(tick);ov.remove();
      if(rbtn){rbtn.disabled=false;rbtn.classList.remove('spin');}
      if(!auto)location.reload();});
}
if(rbtn)rbtn.onclick=function(){doRefresh(false);};
// Auto-refresh on open when the build is stale. The cooldown is what stops a
// failed or no-op rebuild (same timestamp again) from looping forever.
(function(){
  var STALE=600,COOLDOWN=120;
  if(!servedLocally())return;
  var built=parseInt(document.body.getAttribute('data-built')||'0',10);
  if(!built)return;
  var age=Date.now()/1000-built;
  if(age<STALE)return;
  try{
    var last=parseInt(sessionStorage.getItem('fplAutoAt')||'0',10);
    if(Date.now()/1000-last<COOLDOWN)return;
    sessionStorage.setItem('fplAutoAt',String(Math.round(Date.now()/1000)));
  }catch(e){}
  doRefresh(true);
})();
function showTab(id){
  document.querySelectorAll('.pane').forEach(function(p){p.classList.toggle('active',p.id===id);});
  document.querySelectorAll('.tab').forEach(function(t){t.classList.toggle('active',t.dataset.pane===id);});
  if(history.replaceState)history.replaceState(null,'',location.pathname+'#'+id.replace('tab-',''));
}
document.querySelectorAll('.tab').forEach(function(t){t.onclick=function(){showTab(t.dataset.pane);};});
var gsel=document.getElementById('gwsel');
if(gsel)gsel.onchange=function(){
  document.querySelectorAll('.gwpane').forEach(function(p){p.classList.toggle('active',p.dataset.gw===gsel.value);});
};
(function(){var h=(location.hash||'').slice(1);var id='tab-'+h;
  if(h&&document.getElementById(id))showTab(id);})();
"""


def render_site(d, live_by_gw: dict, league, headlines, available_gws: list[int],
                current_gw: int, deadline: str, players: dict | None = None,
                expert_intel=None, formation_rec=None, chip_rec=None,
                chips_available=None, planned_players=None,
                planned_meta: dict | None = None,
                current_in_progress: bool = False) -> str:
    """One tabbed page: Dashboard | My Team (live + planned GW) | League.

    ``current_in_progress``: the current GW isn't finished yet, so My Team
    opens on its live pane rather than the upcoming GW's plan."""
    dash = render_dashboard_html(d, headlines, full_document=False,
                                 expert_intel=expert_intel,
                                 formation_rec=formation_rec, chip_rec=chip_rec,
                                 chips_available=chips_available)
    lg = render_league_html(league, full_document=False, players=players)

    gws = sorted(available_gws)
    # An optional "planned" pane for the upcoming GW (projected pts + form +
    # opponent) becomes the default view when supplied.
    planned_gw = getattr(d, "upcoming_gw", None) if planned_players else None
    plan_default = bool(planned_gw) and not (current_in_progress
                                             and current_gw in live_by_gw)
    planned_pane = ""
    if planned_players and planned_gw:
        meta = planned_meta or {}
        planned_inner = render_planned_pitch(
            planned_players, gw=planned_gw, deadline=deadline,
            entry_name=d.entry_name or "My Team", manager=meta.get("manager", ""),
            formation=meta.get("formation", ""), xi_points=meta.get("xi_points"),
            stats=meta.get("stats"), note=meta.get("note", ""), embed=True)
        planned_pane = (f'<div class="gwpane{" active" if plan_default else ""}" '
                        f'data-gw="{planned_gw}">'
                        f'{planned_inner}</div>')

    opts = ""
    if planned_gw:
        opts += (f'<option value="{planned_gw}"{" selected" if plan_default else ""}>'
                 f'Gameweek {planned_gw} (plan)</option>')
    opts += "".join(
        f'<option value="{g}"{" selected" if (g==current_gw and not plan_default) else ""}>'
        f'Gameweek {g}{" (live)" if g == current_gw and current_in_progress else ""}'
        f'</option>' for g in reversed(gws))
    panes = planned_pane
    for g in gws:
        team = live_by_gw.get(g)
        if not team:
            continue
        inner = render_live_html(team, g, deadline, [], embed=True)
        active = " active" if (g == current_gw and not plan_default) else ""
        panes += f'<div class="gwpane{active}" data-gw="{g}">{inner}</div>'
    team_tab = (f'<div class="gwbar"><label for="gwsel">View gameweek:</label>'
                f'<select id="gwsel" class="gwsel">{opts}</select></div>{panes}')

    topbar = (
        '<div class="topbar"><div class="topbar-in">'
        '<div class="brand"><span class="dot">⚽</span>'
        f'<span>FPL Agent<span class="muted" style="font-weight:600"> · '
        f'{_esc(d.entry_name or "My Team")}</span></span></div>'
        f'<span class="stamp muted" title="Data last refreshed">'
        f'Updated {datetime.now().strftime("%a %d %b %H:%M")}</span>'
        '<div class="tabs">'
        '<button class="tab active" data-pane="tab-dash">📋<span class="lbl"> Dashboard</span></button>'
        '<button class="tab" data-pane="tab-team">⚽<span class="lbl"> My Team</span></button>'
        '<button class="tab" data-pane="tab-league">🏆<span class="lbl"> Varsical</span></button>'
        '</div>'
        '<button id="refreshBtn" class="refresh" title="Re-fetch FPL data and rebuild">'
        '<span class="ico">↻</span><span class="lbl"> Refresh</span></button>'
        '</div></div>')
    body = (
        f'{topbar}<div class="wrap">'
        f'<div id="tab-dash" class="pane active">{dash}</div>'
        f'<div id="tab-team" class="pane">{team_tab}</div>'
        f'<div id="tab-league" class="pane">{lg}</div>'
        f'</div>')
    css = (CSS + DASH_CSS + LIVE_CSS + LEAGUE_CSS + SITE_CSS + EXPERT_CSS
           + PLANNED_CSS + ADVICE_CSS + CHIP_CSS)
    js = JS + SITE_JS + LEAGUE_JS
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FPL Agent — {_esc(d.entry_name or 'My Team')}</title>
<style>{css}</style></head>
<body data-built="{int(datetime.now(timezone.utc).timestamp())}">{body}
<script>{js}</script></body></html>"""


def render_html(squad: Squad, gw: int, deadline: str, season_started: bool,
                headlines: list[Headline], full_document: bool = True) -> str:
    body = _body(squad, gw, deadline, season_started, headlines)
    if not full_document:
        return f"<style>{CSS}</style>{body}<script>{JS}</script>"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FPL Agent — GW{gw} Team Sheet</title>
<style>{CSS}</style>
</head>
<body>
{body}
<script>{JS}</script>
</body>
</html>"""
