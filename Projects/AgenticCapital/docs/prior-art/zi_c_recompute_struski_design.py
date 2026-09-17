"""Independent recompute of the ZI-C baseline under the EXACT market design of
Struski et al. (arXiv:2609.02580): 11 buyers / 11 sellers, reservation prices
0.75..3.25 step 0.25, improvement-rule CDA with a persistent book, one random
active agent per tick, 300 ticks per round, trade at the standing (earlier)
price, both parties exit, orders of exiting parties cleared. ZI-C rule mirrors
their repo's agents/zi.py: buyer ~ U[max(0, bid+0.01), value], seller ~
U[cost, min(u_high, ask-0.01)], 2-decimal grid, pass when the range is empty.
Written from the paper + code description; none of their code is imported."""
import random, statistics as st, sys
def run_round(rng, T=300, u_high=4.0):
    vals=[round(0.75+0.25*i,2) for i in range(11)]
    agents=[("b",v) for v in vals]+[("s",v) for v in vals]
    active=set(range(22)); bid=ask=None; bo=ao=None; trades=[]
    for _ in range(T):
        if not active: break
        i=rng.choice(sorted(active)); typ,res=agents[i]
        if typ=="b":
            lo=0.0 if bid is None else round(bid+0.01,2); hi=res
            if hi<lo: continue
            p=round(rng.uniform(lo,hi),2)
            if ask is not None and p>=ask:
                trades.append((ask,i,ao)); active-= {i,ao}
                if bo in (i,ao): bid=bo=None
                ask=ao=None
            elif bid is None or p>bid: bid,bo=p,i
        else:
            lo=res; hi=u_high if ask is None else round(ask-0.01,2)
            if hi<lo: continue
            p=round(rng.uniform(lo,hi),2)
            if bid is not None and p<=bid:
                trades.append((bid,bo,i)); active-= {i,bo}
                if ao in (i,bo): ask=ao=None
                bid=bo=None
            elif ask is None or p<ask: ask,ao=p,i
    surplus=sum(agents[b][1]-agents[s][1] for _,b,s in trades)
    return trades, surplus
rng=random.Random(20260917); N=int(sys.argv[1]) if len(sys.argv)>1 else 5000
MAXS=sum(max(0,(3.25-0.25*k)-(0.75+0.25*k)) for k in range(11))
eff=[];alpha=[];nt=[];mp=[]
for _ in range(N):
    tr,s=run_round(rng); eff.append(s/MAXS); nt.append(len(tr))
    if tr:
        ps=[p for p,_,_ in tr]; mp.append(st.mean(ps))
        alpha.append(100*(sum((p-2.0)**2 for p in ps)/len(ps))**0.5/2.0)
q=lambda xs,a: sorted(xs)[int(a*len(xs))]
print(f"rounds={N} max_surplus={MAXS}")
print(f"efficiency mean={st.mean(eff):.4f} sd={st.pstdev(eff):.4f} p5={q(eff,.05):.3f} p50={q(eff,.5):.3f} p95={q(eff,.95):.3f}")
print(f"trades mean={st.mean(nt):.3f} dist={ {k:nt.count(k) for k in sorted(set(nt))} }")
print(f"mean price={st.mean(mp):.4f}  alpha mean={st.mean(alpha):.2f}%")
