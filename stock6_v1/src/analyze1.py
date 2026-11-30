import pandas as pd,numpy as np,sys
O=sys.argv[1]; rd=lambda f:pd.read_csv(f'{O}/{f}',dtype={'code':str})
pd.set_option('display.width',250); pd.set_option('display.max_rows',500)
P=rd('design_params.csv'); print(P[['code','sd60','k','core_pct','cap','tranche_over_min_value_20m','px_min','px_max']].round(4).to_string(index=False)); print(rd('data_quality.csv').to_string(index=False)); print(rd('auction_map.csv').how.value_counts().to_dict())
D=rd('design.csv')
a=D.groupby(['code','hold']).agg(dep=('dep_days','max'),dep_any=('dep_days',lambda s:(s>0).sum()),una=('unaffordable',lambda s:(s>0).sum()),r0=('ret','min'),r1=('ret','max'),m0=('mdd','min'),m1=('mdd','max'),mm=('mdd_minute','max'),ex=('avg_exposure','mean'),ts=('time_sells','mean'))
print('DESIGN (9 runs per row: seed3 x rule3)'); print(a.round(3).to_string())
G=rd('grid.csv'); K=['code','mult','core_pct','cap','hold','vacuum','seed']
g=G.groupby(K).agg(dep=('dep_days','sum'),una=('unaffordable','sum'),mdd=('mdd','max'),mddmin=('mdd','min'),mm=('mdd_minute','max'),ret=('ret','min'),retmax=('ret','max'),ex=('avg_exposure','mean'),cash=('dep_cash','sum'),cp=('dep_cap','sum'),buys=('buys','mean')).reset_index()
g['cls']=np.where(g.dep>0,'dep',np.where(g.una>0,'una','ok'))
ok=g[g.cls=='ok'].copy()
ok['A']=ok.mdd<=0.20+1e-12; ok['B']=(~ok.A)&(ok.mdd<=0.30+1e-12)&(ok.ret>=0.60); ok['Am']=ok.mm<=0.20
print('GRID class'); print(pd.crosstab(g.code,g.cls))
t=ok.groupby('code').agg(n=('mdd','size'),A=('A','sum'),Aminute=('Am','sum'),B=('B','sum'),minmdd=('mdd','min'),maxmdd=('mdd','max'),maxret=('ret','max'))
print(t.round(3))
t2=ok[ok.A].groupby('code').agg(retmin=('ret','min'),retmed=('ret','median'),retmax=('ret','max'),exmed=('ex','median'),Apos=('ret',lambda s:(s>0).sum()))
print('A subset');print(t2.round(3))
print('A by hold');print(pd.crosstab(ok.code,[ok.hold,ok.A]))
ok.to_csv(f'{O}/grid_selection.csv',index=False)
top=[]
for c,x in ok.groupby('code'):
    top.append(x.sort_values(['mdd','ret'],ascending=[True,False],kind='stable').head(10))
pd.concat(top).to_csv(f'{O}/grid_top10_min_mdd.csv',index=False)
print('TOP1/min mdd per code');print(pd.concat([x.head(3) for x in top])[K+['mdd','mm','ret','ex','buys']].round(3).to_string(index=False))
for c in ok.code.unique():
    x=ok[(ok.code==c)]
    if not (x.A|x.B).any(): print('NO PASS',c)
if (ok.B).any(): print('B rows');print(ok[ok.B].groupby('code').agg(n=('ret','size'),mdd=('mdd','min'),ret=('ret','max')))
ex=g.groupby('code')[['cash','cp']].agg(lambda s:(s>0).sum()); print('excluded cause(count of configs)');print(ex)
T=rd('tower.csv')
tt=T.groupby(['code','cap_mode','n']).agg(cap=('cap','first'),dep=('dep_days',lambda s:(s>0).sum()),una=('unaffordable',lambda s:(s>0).sum()),r0=('ret','min'),r1=('ret','max'),m0=('mdd','min'),m1=('mdd','max'),ex=('avg_exposure','mean'),sells=('sells','mean'))
print('TOWER');print(tt.round(3).to_string())
print('BH');B=rd('buyhold.csv');print(B[B.seed==200000000][['code','basis','ret','mdd']].round(3).to_string(index=False))
C=rd('combined.csv');print(C.groupby(['group','hold'])[['ret','mdd']].agg(['min','max']).round(3))
