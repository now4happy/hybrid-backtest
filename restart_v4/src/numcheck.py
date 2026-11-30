# interaction/요약 수치를 results.csv 와 equity.csv 에서 다른 방식(pivot)으로 재계산
import pandas as pd
for d in ("out","out/posthoc_raw"):
    R=pd.read_csv(f"{d}/results.csv",dtype={"code":str}); E=pd.read_csv(f"{d}/equity.csv",dtype={"code":str,"date":str}); X=pd.read_csv(f"{d}/interaction.csv",dtype={"code":str})
    K=["code","seed","mode","vacuum"]; R["unf"]=R.buy_unfilled+R.sell_unfilled
    # 종가 MDD 는 equity.csv 에서 직접
    E["pk"]=E.groupby(["variant",*K]).equity.cummax(); E["pk"]=E[["pk","seed"]].max(axis=1); E["dd"]=1-E.equity/E.pk
    M=E.groupby(["variant",*K]).dd.max()
    P={c:R.pivot_table(index=K,columns="variant",values=c) for c in ("final","unf","mdd_close","mdd_minute")}
    P["mdd_close"]=M.unstack(0).reorder_levels(K).sort_index()
    inc=R.groupby(K).unaffordable.max()>0
    for r in ("open","reach","through"):
        g=X[X.rule==r].set_index(K).sort_index()
        for c,col,tol in (("final","final",.5),("unf","unf",0),("mdd_close","mdd_close",1e-9),("mdd_minute","mdd_minute",1e-9)):
            t=P[c]; I=(t[f"BS-{r}"]-t[f"B-{r}"]-t[f"S-{r}"]+t["off"]).sort_index()
            assert (I-g[f"{col}_I"]).abs().max()<1e-6,(d,r,c)
            print(d,r,c,"differ",int(((I.abs()>tol)&~inc.sort_index()).sum()),"/",int((~inc).sum()))
print("NUMCHECK OK")
