#!/usr/bin/env python3
"""Which simple signals have predicted the next five gameweeks this season?

    python3 scripts/backtest_signals.py

For each cutoff gameweek, regular starters (60%+ of minutes so far) are ranked
by a signal known at that point and compared with the points they then scored
over the following five gameweeks:

  ppg        points per appearance so far
  ppg_fdr    ppg x the model's fixture-difficulty multiplier
  ppg_fix    ppg x fixture difficulty x team-strength mismatch
  ppg_full   ppg x both, x the own-team multiplier (what score_players applies)
  form       average points over the last four gameweeks
  form_full  form x the same multipliers
  blend      half ppg, half form
  price      today's price (prices move little, so a fair stand-in)

It tests the model's multipliers and the raw inputs, not ``score_players``
itself (``ep_next`` and the per-90 stats are not archived per gameweek — log
them to test the full projection). Team strengths are today's values, so the
multiplier columns flatter themselves slightly. Read-only, public endpoints;
finished gameweeks are cached under data/live/.

2026-12-18, cutoffs GW6-11: the multipliers help a little (rank correlation
0.21 -> 0.26 on ppg), recent form x fixtures is the best of these for
forwards (0.29), and price tracks midfielders' and forwards' returns about as
well as ppg does (0.19 / 0.23) — nothing here predicts midfielders well.
"""
import collections
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fpl_agent import api, live as live_mod, model  # noqa: E402

boot = api.bootstrap()
fx = api.fixtures()
done = [e["id"] for e in boot["events"] if e["finished"]]
live = {g: {e["id"]: e["stats"] for e in live_mod._get_shared(
            f"{live_mod.BASE}/event/{g}/live/", immutable=True)["elements"]}
        for g in done}
el={e["id"]:e for e in boot["elements"]}
strength=model.team_strength_map(boot)
by_team=collections.defaultdict(list)
for f in fx:
    if f.get("event"):
        by_team[f["team_h"]].append((f["event"],f["team_a"],f["team_h_difficulty"]))
        by_team[f["team_a"]].append((f["event"],f["team_h"],f["team_a_difficulty"]))
def mult(team,gws,fdr=True,mis=True,tm=True,pos=3):
    ms=[]
    for ev,opp,d in by_team[team]:
        if ev in gws:
            m=1.0
            if fdr: m*=model._fdr_multiplier(d)
            if mis: m*=model._mismatch_multiplier(strength[team],strength[opp])
            ms.append(m)
    base=sum(ms)   # sum over fixtures = expected matches weighted
    if tm: base*=model._team_multiplier(pos,strength[team])
    return base
def spearman(x,y):
    def rk(v):
        o=sorted(range(len(v)),key=lambda i:v[i]); r=[0]*len(v)
        i=0
        while i<len(o):
            j=i
            while j+1<len(o) and v[o[j+1]]==v[o[i]]: j+=1
            for k in range(i,j+1): r[o[k]]=(i+j)/2
            i=j+1
        return r
    rx,ry=rk(x),rk(y); mx,my=st.mean(rx),st.mean(ry)
    num=sum((a-mx)*(b-my) for a,b in zip(rx,ry)); den=(sum((a-mx)**2 for a in rx)*sum((b-my)**2 for b in ry))**.5
    return num/den if den else 0
res=collections.defaultdict(list); topk=collections.defaultdict(list)
for g in range(6, max(done) - 3):
    past=range(1,g); fut=list(range(g,g+5))
    for pos in (1,2,3,4):
        rows=[]
        for pid,e in el.items():
            if e["element_type"]!=pos: continue
            mins=sum(live[w].get(pid,{}).get("minutes",0) for w in past)
            apps=sum(1 for w in past if live[w].get(pid,{}).get("minutes",0)>0)
            if mins < 0.6*90*(g-1): continue          # regular starters only
            pts=sum(live[w].get(pid,{}).get("total_points",0) for w in past)
            ppg=pts/apps
            last4=[live[w].get(pid,{}).get("total_points",0) for w in range(g-4,g)]
            form=sum(last4)/4
            tgt=sum(live[w].get(pid,{}).get("total_points",0) for w in fut)
            t=e["team"]
            rows.append(dict(ppg=ppg*5, ppg_fix=ppg*mult(t,fut,tm=False), ppg_full=ppg*mult(t,fut,pos=pos),
                             ppg_fdr=ppg*mult(t,fut,mis=False,tm=False), form=form*5, form_full=form*mult(t,fut,pos=pos),
                             blend=(0.5*ppg+0.5*form)*5, price=e["now_cost"], tgt=tgt))
        if len(rows)<12: continue
        for k in rows[0]:
            if k=="tgt": continue
            res[(pos,k)].append(spearman([r[k] for r in rows],[r["tgt"] for r in rows]))
            n=max(3,len(rows)//5)
            topk[(pos,k)].append(st.mean(r["tgt"] for r in sorted(rows,key=lambda r:-r[k])[:n]))
        topk[(pos,"ALL regulars")].append(st.mean(r["tgt"] for r in rows))
keys=["ppg","ppg_fdr","ppg_fix","ppg_full","form","form_full","blend","price"]
print("Spearman rank correlation with actual points over the next 5 GWs (regular starters, cutoffs GW6-11)")
print(f'{"":<4}'+"".join(f"{k:>10}" for k in keys))
for pos in (1,2,3,4):
    print(f'{model.POS_NAME[pos]:<4}'+"".join(f"{st.mean(res[(pos,k)]):>10.2f}" for k in keys))
print(f'{"all":<4}'+"".join(f"{st.mean(st.mean(res[(p,k)]) for p in (1,2,3,4)):>10.2f}" for k in keys))
print("\nMean actual next-5-GW points of the top 20% picked by each predictor (vs all regulars)")
print(f'{"":<4}'+"".join(f"{k:>10}" for k in keys)+f'{"ALL":>10}')
for pos in (1,2,3,4):
    print(f'{model.POS_NAME[pos]:<4}'+"".join(f"{st.mean(topk[(pos,k)]):>10.1f}" for k in keys)+f'{st.mean(topk[(pos,"ALL regulars")]):>10.1f}')
