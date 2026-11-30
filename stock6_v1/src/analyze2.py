import pandas as pd,numpy as np,sys
O=sys.argv[1]; rd=lambda f:pd.read_csv(f'{O}/{f}',dtype={'code':str,'date':str})
pd.set_option('display.width',250); pd.set_option('display.max_rows',500)
S=rd('sensitivity.csv'); K=['code','hold','seed','rule']
b=S[S.variant=='base'].set_index(K)
rows=[]
for v,x in S.groupby('variant'):
    x=x.set_index(K)
    if v in('base',):continue
    if v=='am_window_with_am':
        ref=S[S.variant=='am_window_open_only'].set_index(K)
    elif v in ('post_design_fresh','am_window_open_only'): ref=None
    else: ref=b.loc[x.index]
    if ref is not None:
        ref=ref.loc[x.index]; dr=(x.ret-ref.ret)*100; dm=(x.mdd-ref.mdd)*100
        rows.append((v,len(x),int(((dr.abs()>1e-9)|(dm.abs()>1e-9)).sum()),dr.min(),dr.max(),dm.min(),dm.max(),int((x.dep_days>0).sum())))
r=pd.DataFrame(rows,columns=['variant','n','changed','dret_min_pp','dret_max_pp','dmdd_min_pp','dmdd_max_pp','dep_runs']);print(r.round(3).to_string(index=False)); r.to_csv(f'{O}/sensitivity_summary.csv',index=False)
w=S[S.variant.isin(['am_window_with_am','am_window_open_only'])]
p=w.pivot_table(index=K,columns='variant',values=['ret','mdd','sweep_sells'])
d=pd.DataFrame({'dret':(p['ret']['am_window_with_am']-p['ret']['am_window_open_only'])*100,'dmdd':(p['mdd']['am_window_with_am']-p['mdd']['am_window_open_only'])*100}).reset_index()
am=d[d.code!='475050'].groupby('code')[['dret','dmdd']].agg(['min','max']).round(3);print(am)
pdx=S[S.variant=='post_design_fresh'].groupby(['code','hold']).agg(r0=('ret','min'),r1=('ret','max'),m1=('mdd','max'),dep=('dep_days',lambda s:(s>0).sum()));print(pdx.round(3).unstack().to_string())
D=rd('design.csv')
L=D.groupby('code')[['fills','fill_gt_10pct','fill_gt_barvol','am_sell_qty','time_sells','time_loss_sells','merges','vac','sweep_sells','buy_unfilled','sell_unfilled']].sum();print(L.to_string()); L.to_csv(f'{O}/liquidity.csv')
T=rd('trades.csv'); am_=T[T.kind=='sweep_am'].groupby('code').size();print('am sells rows',am_.to_dict())
E_=rd('equity.csv');h=E_[(E_.code=='010120')&(E_.halt==1)];x=h.groupby(['hold','seed','rule']).shares.max();print('LS held during halt runs',int((x>0).sum()),len(x))
V=rd('dividends.csv');print(V[V.strategy=='sniper'].groupby(['code','date'])[['qty','amount']].agg(['min','max']))
print('vac effect in grid'); G=rd('grid.csv'); a=G.pivot_table(index=['code','mult','core_pct','cap','hold','seed','rule'],columns='vacuum',values='ret'); print(int((abs(a[True]-a[False])>1e-12).sum()),len(a))
# per-symbol max mdd across design runs by hold, excluding dep/unaff
c=D.copy(); c['bad']=(c.dep_days>0)|(c.unaffordable>0)
m=c.groupby(['hold','code']).agg(mdd=('mdd','max'),bad=('bad','sum'))
print(m.loc[:, :].reset_index().sort_values(['hold','mdd'],ascending=[True,False]).groupby('hold').head(2))
g=rd('grid_selection.csv'); print('allA rows ret>=.6',int((g.ret>=0.6).sum()), 'ex quantiles A', g[g.A].ex.quantile([.1,.5,.9]).round(3).to_dict())
