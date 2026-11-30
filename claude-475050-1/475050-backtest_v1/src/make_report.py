"""REPORT.md 생성. python3 make_report.py <config> <out> <REPORT.md>"""
import sys, json
import pandas as pd
cfg = json.load(open(sys.argv[1])); O = sys.argv[2]
rd = lambda f: pd.read_csv(f"{O}/{f}")
def md(head, rows): return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])
pc = lambda v, s=False: f"{v*100:+.2f}%" if s else f"{v*100:.2f}%"
span = lambda s, sg=False: pc(s.min(), sg) if abs(s.max()-s.min()) < 5e-7 else f"{pc(s.min(), sg)} ~ {pc(s.max(), sg)}"
won = lambda v: f"{v:,.0f}"
code = cfg["code"]; V = json.load(open(f"{O}/data_validation.json"))
T = rd("table2.csv"); B = rd("buyhold.csv"); bh = B[(B.basis == "with_div") & (B.seed == 1_000_000)].iloc[0]; bhp = B[(B.basis == "price_only") & (B.seed == 1_000_000)].iloc[0]
L = []; w = L.append
def table2(sw, seed, rule):
    g = T[(T.sweep == sw) & (T.seed == seed) & (T.rule == rule)]
    rows = [[f"코어 {r.core:.2f}%", f"{r.seed_pct:.2f}%", f"{r.mag:.2f} 회분", won(r.final), pc(r.ret, True), pc(r.cagr, True), pc(-r.mdd), f"{int(r.block)} 회", int(r.unaffordable), pc(r.mdd_minute * -1), pc(r.avg_exposure)] for r in g.itertuples()]
    return md(["코어 비중", "전체 시드", "기본 탄창", "기말 총자산(원)", "총수익률", "연평균CAGR", "최대 MDD", "시드고갈 차단", "1주 부족", "분봉 MDD(추가)", "평균 투입비중(추가)"], rows)
def same(sw, seed):
    g = T[(T.sweep == sw) & (T.seed == seed)].pivot(index="core", columns="rule", values="final")
    return [float(c) for c in g.index if g.loc[c].max() - g.loc[c].min() > 1e-6]
g19 = T[(T.sweep == "off") & (T.seed == 1_000_000) & (T.core == 19)]
T1 = T[(T.sweep == "off") & (T.seed == 1_000_000)]
S = rd("tenf_summary.csv"); P = rd("posthoc_tenf_summary.csv")
w(f"""방: 하이브리드 백테스트

# {code} 단일 종목 백테스트 v1 — REPORT

## 1. 결론
- **표 2 (1F=100만원, 시간외 미발동):** 코어 9개 모두 고갈 차단 0회. 총수익률 {span(T1.ret, True)}, 최대 MDD {pc(T1['mdd'].min())} ~ {pc(T1['mdd'].max())}(낙폭 크기). 코어 19%는 {span(g19.ret, True)} / MDD {pc(-g19['mdd'].max())}. 같은 기간 단순보유(분배금 포함)는 {pc(bh.ret, True)} / MDD {pc(-bh['mdd'])}.
- 평균 투입비중이 코어 19%에서 {pc(g19.avg_exposure.iloc[0])}입니다. 낮은 MDD에는 '적게 투자한 효과'가 섞여 있어 단순보유와 같은 위험 수준의 비교가 아닙니다.
- **10F (잠근 기본안):** F1이 7층에 닿지 못해(최대 6층) **완성 0개, 2F 이상 시작 0회**. 이 결과는 '완성 전에도 일반 매도가 작동한다'는 Claude 가정(F1~F3)에 달려 있습니다.
- **10F 사후 보조안(결과를 본 뒤 추가, 완성 전 매도 없음):** 2개 시작, **1개 완성**(2024-08-05, 91주, 원가 698,815원). 2F는 미완성. 10F에는 어느 쪽도 도달하지 못했습니다.
- 단일 종목·단일 구간의 결과입니다. 설정의 순위·추천·최적 선택은 하지 않았습니다. 전량 체결 가정이 약합니다(§7).
- F 규칙, 표 2 시드, 시간외 처리, 봉 라벨, 2025년 분배금은 확인이 필요합니다(§11).
""")
w("## 2. Part 1 — 데이터 검증")
x, y = V["adjusted_exdate"], V["adjusted_listing"]
C = rd("crosscheck_stock6.csv")
w(md(["항목", "결과"], [
 ["SHA256", "지시값과 일치"], ["봉/거래일", f"{V['rows']:,}봉 / {V['days']}일. 평가 {V['in_period_days']}일 (제외 {', '.join(V['excluded_days'])})"],
 ["하루 봉 수", f"390봉 {V['bars_per_day']['390']}일, 330봉 {V['bars_per_day']['330']}일(2025-01-02, 2026-01-02: 10:01 시작)"],
 ["특수일", "2024-11-14, 2025-11-13, 2026-11-19 는 10:01~16:30 (수능일 처리)"],
 ["중복·정렬·OHLC 모순", f"중복 {V['dup']}, 정렬 정상, 모순 {V['ohlc_invalid']}"],
 ["15:30 마감봉", f"689일 모두 마감봉 있음(수능일은 16:30). 거래량 0인 날 {', '.join(V['auction_zero_volume_days'])}. 15:21~15:29 {V['rows_1521_1529_regular']:,}행은 모두 거래량 0"],
 ["15:35 봉", "정규일 0건. 대용 규칙 미적용 (수능일 3건은 장중 봉)"],
 ["거래량 0 봉", f"{V['zero_volume_rows']:,}행"],
 ["5원 호가에 안 맞는 가격", f"{V['off_5won_rows']:,}행, 처음 {V['off_5won_first_date']}. 마감봉에는 0건. 원인 미확인. 가격은 고치지 않음"],
 ["adjusted 대조: 04-30 샘플", f"{x['matched']}봉 비율 1.0000, 가격 차이 0. **샘플이 04-30 12:11 부터라 배당락일(04-29)과 그 전날은 없음**"],
 ["adjusted 대조: 상장 주간(02-02)", f"adjusted/raw = {y['ratio_min']:.6f} ~ {y['ratio_max']:.6f}. 근거 파일의 0.9938 하나로는 설명 안 됨. 거래량 차이 {y['volume_diff_rows']}봉"],
 ["일봉 종가 대조(토스 일봉 API)", "**미실행** (API 접근 없음, 저장소에 일봉 자료 없음)"],
 ["대체 대조: stock6 키움(원주가 복원)", "겹치는 261일 중 261일 마감가 정확히 일치 (stock6 원장의 평가액/주식수로 역산, 보유가 있는 설정 기준). 토스 일봉 대조를 대신하지는 않음"],
]))
w(f"""
**봉 라벨.** stock6 원장의 매수 체결(키움 판정 봉의 다음 봉 시가) 117건을 토스 시가와 대조했습니다. 토스에서 '키움 판정 라벨 + k분' 봉의 시가를 보면 k=2(같은 체결 봉이 토스에서는 라벨 +1분)일 때 113건이 일치하고, k=0·1·3은 33·42·45건입니다(일회성 대조, 스크립트는 VERIFY에 설명). 토스 라벨을 봉 종료 시각으로 해석해 연속매매 봉만 -1분 변환했습니다(동시호가 15:30은 유지). 이 해석은 대조에 근거한 추정이며 토스 공식 명세는 미확인입니다. 변환하지 않은 결과는 §8 `label_raw`.

**분배금.** 근거 파일은 60원(배당락일 2026-04-29)만 있습니다. 제3자 사이트(etfshopping.com/etf/475050/dividend)에는 2025-04-30 기준 5원(지급 05-07)도 있습니다. 배당락일은 그 페이지에 없습니다. 60원과 5원(배당락 2025-04-29로 추정)을 합친 누적 계수는 약 0.99332~0.99333으로 상장 주간 관측값과 근사 일치합니다(관측 구간 상단과 약 0.000006 차이 이내). 공시 원문은 미확인이라 **기본은 60원만**, 5원 추가는 §8 민감도입니다. raw 데이터라 가격 복원은 하지 않았고, 분배금은 전일 마감 보유분 x 금액을 세전 미수금으로 자산에 더했습니다(지급일·세금·재투자 미반영).

**stock6 재현 대조.** 겹치는 261일을 토스 데이터 + stock6 설정(시가 스윕 켬)으로 다시 돌렸습니다. {len(C)}개 설정에서 MDD 차이 최대 {(C.toss_mdd-C.kiwoom_mdd).abs().max()*100:.3f}%p, 수익률 차이 중앙값 {(C.toss_ret-C.kiwoom_ret).abs().median()*100:.2f}%p·최대 {(C.toss_ret-C.kiwoom_ret).abs().max()*100:.2f}%p, 매수 횟수 일치 {(C.toss_buys==C.kiwoom_buys).sum()}개. 완전 재현은 아닙니다. 차이 원인은 분해하지 않았습니다(거래량 0 채움 봉, HA 연속값 차이가 후보이나 미확인). `out/crosscheck_stock6.csv`
""")
w("## 3. Part 3 — 원작자 표 2 형식 (시드 1,000,000원)\n조건: 60/30/10 바벨 복리 · 7층 [-1,-2,-3,-4,-5,-6,-8%] · 진공 끔 · 캡 없음 · 보유 제한 없음 · 수수료 0.07% · 매도세 0 · SGOV 이자 0. ETF 시간외 봉이 없어 **시간외 +4% 스윕 미발동**. 기간 2024-01-30~2026-11-26, KRW.\n")
w(f"체결 규칙 3종 중 값이 갈리는 코어(시간외 미발동, 100만원): {same('off',1_000_000) or '없음(open·reach·through 동일)'}. 아래는 open 규칙, 전체는 `out/table2.csv`.\n")
w(table2("off", 1_000_000, "open"))
w(f"\n**기준선 — 단순보유** (첫날 마감가 {won(bh.entry)}원에 정수 {int(bh.qty)}주, 매수 수수료 0.07%, 매도비용 미반영): 분배금 포함 {won(bh.final)}원, {pc(bh.ret,True)}, CAGR {pc(bh.cagr,True)}, MDD {pc(-bh['mdd'])} / 가격만 {pc(bhp.ret,True)}, MDD {pc(-bhp['mdd'])}.\n")
w("MDD는 마감가 일별 평가액 기준입니다. 원작 표의 MDD 산식은 미확인입니다. 원작 SOXL 5년 USD 표와는 종목·기간·통화·데이터가 달라 수치를 직접 비교하지 않습니다.\n")
w("### 3-1. 비교: 시가 스윕 유지 (stock6 D6 방식, open 규칙)\n" + table2("sweep_open", 1_000_000, "open") + f"\n\n규칙별로 갈리는 코어: {same('sweep_open',1_000_000) or '없음'}\n")
w("### 3-2. 보조: 시드 2,000만원 (파일 02 표기), 시간외 미발동, open\n" + table2("off", 20_000_000, "open") + f"\n\n2,000만원에서는 지정가 상한(1회분/수량)이 빡빡해져 규칙별 값이 갈리는 코어가 있습니다: {same('off',20_000_000)}. 시가 스윕 유지 시 코어 28%는 고갈 차단 3회.\n")
w("## 4. Part 2 — 엔진 풀 그리드 (1종목 x 3시드, 단리)\nv30.py·v50.py는 stock6 파일 바이트 그대로입니다. 설계값 k=0.75, 1회분 25%, 캡 100은 stock6 값을 가져왔습니다. **2025-11 이후 창에서 만든 값이라 2024~2025 구간에는 미래 정보가 섞입니다.**\n")
G = rd("grid.csv"); rows = []
for sw, nm in (("off", "시간외 미발동(기본)"), ("sweep_open", "시가 스윕 유지(비교)")):
    a = G[G.sweep == sw].assign(dep=lambda z: z.dep_cash + z.dep_cap).groupby(["mult","core_pct","cap","hold","vacuum","seed"]).agg(dep=("dep","max"), cash=("dep_cash","max"), capd=("dep_cap","max"), un=("unaffordable","max"), hi=("mdd","max"), lo=("mdd","min"), rmin=("ret","min"), rmax=("ret","max"), expo=("avg_exposure","mean"))
    ok = a[(a.dep == 0) & (a.un == 0)]; A = ok[ok.hi <= .2]; Bn = ok[(ok.hi > .2) & (ok.hi <= .3) & (ok.rmin >= .6)]
    rows.append([nm, len(G[G.sweep == sw]), len(a), int((a.dep > 0).sum()), int((a.cash > 0).sum()), int((a.capd > 0).sum()), int(((a.dep == 0) & (a.un > 0)).sum()), len(ok), len(A), len(Bn), f"{pc(ok.rmin.min(),True)} / {pc(ok.rmin.median(),True)} / {pc(ok.rmax.max(),True)}", f"{pc(ok.lo.min())} / {pc(ok.hi.median())} / {pc(ok.hi.max())}", f"{pc(ok.expo.min())} ~ {pc(ok.expo.max())}"])
w(md(["구분","실행","설정(3규칙 묶음)","고갈 제외","└현금 부족","└캡 차단","1주 부족(비교 불가)","비교 대상","MDD 선택 조건 A 충족","B 충족","총수익 최소/중앙/최대","MDD 최소/중앙/최대","평균 투입비중"], [list(r) for r in rows]))
w("\n└ 두 항목은 한 설정에 겹칠 수 있습니다. 총수익은 기간 합계(연율화 안 함). A = 세 규칙 모두 MDD 20% 이하. MDD로 제외한 설정은 없습니다. 격자 전체는 `out/grid.csv`.\n")
w("### 4-1. 설계안 (k 0.75 / 25% / 캡 100 / 진공 켬, 시간외 미발동) — 범위는 세 체결 규칙")
D = rd("design.csv"); D = D[D.sweep == "off"]; rows = []
for (seed, hold), g in D.groupby(["seed","hold"]):
    rows.append([f"{seed//10000:,}만", hold or "제한 없음", span(g.ret, True), span(g['mdd']), int(g.dep_cash.max()), int(g.dep_cap.max()), int(g.unaffordable.max()), int(g.time_sells.max()), pc(g.avg_exposure.mean())])
w(md(["시드","보유(거래일)","총수익률","MDD","현금 부족","캡 차단","1주 부족","만기 매도(최대)","평균 투입비중"], rows))
w("\n보유 제한 없음은 고갈(현금 부족)이 있어 E1에 따라 제외 대상입니다. 1회분이 시드의 15%(=60%x25%)라 7층을 다 채울 현금이 없습니다.\n")
w("### 4-2. 탑쌓기 (별도 계좌, stock6 T1~T6) — 범위는 세 규칙·두 캡")
W = rd("tower.csv"); rows = [[f"{s//10000:,}만", f"+{n}%", span(g.ret,True), span(g['mdd']), int(g.buys.max()), int(g.sells.max()), int(g.dep_cash.max()), int(g.dep_cap.max()), int(g.unaffordable.max())] for (s,n), g in W.groupby(["seed","n"])]
w(md(["시드","상승 간격","총수익률","MDD","매수","매도","현금 부족","캡 차단","1주 부족"], rows))
w("\n탑쌓기도 고갈 1회 이상 행은 E1 제외 대상입니다.")
w("\n## 5. Part 4 — 10F 테스트 (F당 100만원, 코어 19%, 복리, 진공 끔)\n### 적용한 F 규칙\n- 근거 파일: F당 100만원, 10F까지, 앞 F 완성 뒤 눌림 신호 때 새 F, 새 Q_fixed, 완성 후 최소 1년 매도 금지, '7층 x 13주'.\n- Claude 가정: Q_fixed = 사이클 첫 매수 때 계산해 층마다 같은 수량 / 완성 = 처음 7층 / 완성 후 추가 매수 없음 / 1년 뒤 표준 매도 재개(비교안: 계속 보유) / 눌림 신호는 앞 F 완성 시점 L1 대비 r1=-1%, r7=-8% / F의 지정가 매수 상한은 확정봉 종가x1.003. 전문은 docs/CRITERIA.md.\n")
w("### 5-1. 잠근 기본안")
rows = []
for sw, nm in (("off","시간외 미발동"),("sweep_open","시가 스윕 유지")):
    g = S[S.sweep == sw]
    rows.append([nm, int(g.f_started.max()), int(g.f_done.max()), won(g.pnl.iloc[0]), span(g.ret_on_committed,True), span(g.ret_on_10m,True), span(g.mdd_committed_twr), span(g.mdd_10m), won(g.max_cash_used.max()), int(g.dep_cash.max()), int(g.unaffordable.max())])
H = ["구분","F 시작","F 완성","손익(원)","총수익률(투입 F)","총수익률(1,000만)","MDD(투입 F)","MDD(1,000만)","최대 보유원가(원)","현금 부족","1주 부족"]
w(md(H, rows))
f1 = rd("tenf_f.csv"); f1 = f1[(f1.sweep=="off")&(f1.rule=="open")&(f1.gate=="r1")&(f1.after_1y=="sell_after_1y")].iloc[0]
w(f"\nF1: 매수 {int(f1.buys)}회, 매도 {int(f1.sells)}건, 0주 졸업 {int(f1.grads)}회, 최대 6층. r1/r7, 1년 뒤 처리 방식은 완성이 없어 결과에 영향이 없습니다.\n\n**표 2(1F, 코어 19%)와 비교:** 표 2는 {span(g19.ret,True)}, MDD {pc(g19['mdd'].max())}. 10F 기본안 F1은 {pc(f1.ret,True)}. 차이는 Q_fixed(수량 고정)와 지정가 상한 가정에서 옵니다. 같은 F1이라도 두 수치는 같지 않습니다.\n")
w("### 5-2. 사후 보조안 — 완성 전 매도 없음 (결과를 본 뒤 추가, 잠근 기준 밖)")
rows = []
for (g_, a_), g in P.groupby(["gate","after_1y"], sort=False):
    rows.append([g_, "1년 뒤 매도" if a_=="sell_after_1y" else "계속 보유", int(g.f_started.max()), int(g.f_done.max()), won(g.pnl.iloc[0]), span(g.ret_on_committed,True), span(g.ret_on_10m,True), span(g.mdd_committed_twr), span(g.mdd_10m), won(g.max_cash_used.max()), int(g.dep_cash.max()), int(g.unaffordable.max())])
w(md(["신호","1년 뒤"] + H[1:], rows))
PF = rd("posthoc_tenf_f.csv"); PF = PF[PF.rule=="open"]
w("\n" + md(["신호","1년 뒤","F","시작","완성","매수","매도","기말 보유주","F 수익률"], [[r.gate, "매도" if r.after_1y=="sell_after_1y" else "보유", r.f, int(r.start), "-" if pd.isna(r.done) else int(r.done), r.buys, r.sells, r.end_shares, pc(r.ret,True)] for r in PF.itertuples()]))
w("\n'MDD(투입 F)'는 새 F 투입금을 수익으로 세지 않는 시간가중 곡선, 'MDD(1,000만)'은 미사용 현금까지 넣은 곡선입니다. 2F는 미완성인 채 끝났고, 7층을 채우지 못해 3F는 시작하지 않았습니다.\n")
w("## 6. 진입 최소 시드\n근거 파일의 75,395원은 2026-11-30 종가 8,595원 ÷ 0.114 입니다(1층 1주 기준, 7층 완성 자금이 아닙니다). 2026-11-30은 평가 기간 밖입니다. 100만원 F의 '1층 13주, 7층 91주 약 782,145원'도 같은 가격 기준의 산술 예시이며, 실제 Q_fixed는 시작 가격에 따라 달라집니다(`out/tenf_f.csv`).\n")
w("## 7. 유동성 — 체결 수량이 체결 봉 거래량을 넘는 비율")
rows = []
for sw in ("off",):
    for seed, g in D.groupby("seed"):
        rows.append(["설계안(25%)", f"{seed:,}", int(g.fills.sum()), pc(g.fill_gt_10pct.sum()/g.fills.sum()), pc(g.fill_gt_barvol.sum()/g.fills.sum())])
for seed in (1_000_000, 20_000_000):
    g = T[(T.sweep=="off")&(T.seed==seed)]; rows.append(["표 2 (9코어)", f"{seed:,}", int(g.fills.sum()), pc(g.fill_gt_10pct.sum()/g.fills.sum()), pc(g.fill_gt_barvol.sum()/g.fills.sum())])
g = S[(S.sweep=="off")&(S.gate=="r1")&(S.after_1y=="sell_after_1y")]; rows.append(["10F 기본안", "1,000,000/F", int(g.fills.sum()), "미집계", pc(g.fill_gt_barvol.sum()/g.fills.sum())])
w(md(["대상","시드(원)","체결(규칙·설정 합산)","봉 거래량 10% 초과","봉 거래량 초과"], rows))
w("\n**전량 체결 가정이 약합니다.** 특히 6천만·2억 결과는 실제 체결 가능한 성과로 읽으면 안 됩니다. 거래량 0인 채움 봉의 체결도 초과에 포함됩니다. 호가 잔량·슬리피지·시장충격은 반영하지 않았습니다.\n")
w("## 8. 민감도 (한 번에 하나, 기본 = 시간외 미발동) — 기본 대비 차이(%p)")
Q = rd("sensitivity.csv"); M = Q.merge(Q[Q.variant=="base"], on=["set","hold","seed","rule","core"], suffixes=("","_b")); rows=[]
for (st, v), g in M[M.variant!="base"].groupby(["set","variant"]):
    dr=(g.ret-g.ret_b)*100; dm=(g['mdd']-g['mdd_b'])*100
    rows.append(["설계안" if st=="design" else "표 2(100만)", v, len(g), f"{dr.min():+.2f} / {dr.median():+.2f} / {dr.max():+.2f}", f"{dm.min():+.2f} / {dm.median():+.2f} / {dm.max():+.2f}"])
w(md(["대상","변형","건수","총수익률 차 최소/중앙/최대","MDD 차 최소/중앙/최대"], rows))
F = rd("sensitivity_10f.csv")
w("\n10F 기본안은 모든 변형에서 완성 0개: " + str(bool((F.f_done==0).all())) + ". 총수익률(투입 F) " + ", ".join(f"{v} {pc(g.ret_on_committed.iloc[0],True)}" for v,g in F.groupby("variant",sort=False)) + ". 사후 보조안에는 민감도를 돌리지 않았습니다.\n\n변형: sweep_open=시가 스윕 유지, label_raw=봉 라벨 변환 없음, drop_zero_vol=거래량 0 연속매매 봉 제거, div_add_2025=5원 추가, div_none=분배금 없음. 설계안은 라벨·빈 봉·스윕 처리에 따라 수익률이 수 %p씩 달라집니다.\n")
w(f"""## 9. Part 5 — 파이프라인
| 단계 | 명령 (각각 따로 실행) | 상태 |
|---|---|---|
| 1 다운로드 | `src/fetch_toss.py` | **미실행·미검증** (토큰 발급 안 함. 일부 API 파라미터명 미확인이라 인자로 받음) |
| 1.5 검증 | `src/validate.py <config> <csv> <out> [summary.json]` | 실행 |
| 2 CSV 변환 | `src/convert.py <config> <csv> <out.csv>` | 실행(run 안에서도 호출) |
| 3 엔진·표 2·10F | `src/run.py <config> <csv> <out> [grid table2 tenf sens]` | 실행 |
| 4 대조 | `src/verify.py <config> <csv> <out>` | 실행 |
| 5 REPORT | `src/make_report.py <config> <out> <REPORT.md>` | 실행 |

- 종목 정보는 `config/<종목>.json`(코드, ETF 여부, 기간, 특수일, 분배금, 설계값, 데이터 해시)에만 있습니다. 새로 쓴 파이썬 파일에는 종목 코드 475050이 없습니다. 원본 v50.py에는 stock6용 상수로 남아 있고, 새 코드는 필요한 모듈 값만 설정으로 덮어씁니다.
- 합성 가짜 종목 TEST01(주식, 매도세 있음)로 validate→run→사후안→verify 통과. 실제 두 번째 종목은 돌리지 않았습니다.
- 한계: make_report.py의 본문 설명 일부(데이터 특이점·해석)는 이번 종목용 서술이라, 다른 종목에는 표만 재사용하고 문장은 다시 써야 합니다. crosscheck_stock6.csv·사후안 파일이 있어야 REPORT가 생성됩니다. 설계값(k·1회분·캡)은 종목별로 사람이 정해 설정에 넣어야 합니다. 자동 산출은 넣지 않았습니다.
- 운영: 판정은 하루 1회(14:29 완결봉)이므로 10종목도 하루 한 번의 일괄 점검 구조가 됩니다. 단 HA 대기는 15:19까지 이어질 수 있고, 매도 스윕(켜는 경우)은 별도 시점입니다.

### 10종목 운영 설계 비교 (설계만, 실행·검증 안 함)
| 항목 | ① 종목별 독립 F (근거 파일의 추천) | ② 공유 현금 풀 + 우선순위 | ③ 활성 종목 제한(로테이션) |
|---|---|---|---|
| 자금 | 종목마다 100만원/F, 최대 10F | 풀 하나를 10종목이 공유 | 활성 3개만 사용 |
| 최대 약정 자금 | 10 x 10F x 100만 = 1억원 | 풀 크기 미정 | 미정(동시 활성 3, 보유 전환분은 누적) |
| 고갈 영향 | 해당 종목에 한정 | 다른 종목 매수에 번짐 | 활성 3개 사이, 보유분 자금은 묶임 |
| 유휴 자금 | 많을 수 있음 | 상대적으로 적음 | 상대적으로 적음 |
| 추가 규칙 | 거의 없음 | 우선순위(낙폭순·선착순·순번) | 활성·교체 순서, 비활성 기회 포기 |
| 백테스트 | 지금 파이프라인을 종목별 반복 | 포트폴리오 단위 시뮬레이터 필요 | 상태 전환 시뮬레이터 필요 |
| 이번 구현 | 구조상 지원(1종목만 검증) | 미구현 | 미구현 |

②·③의 자금 효율은 시험하지 않았으므로 우열은 판단하지 않습니다. ①에서 종목별 곡선을 더할 때는 달력(상장일·정지일) 정렬이 따로 필요합니다.

## 10. 한계
- {code} 한 종목, 약 34개월 한 구간. 표본 밖 검증 아님. 기준 잠금 전에 가격 구조와 stock6의 {code} 일부 결과를 본 상태입니다.
- 1분봉 안의 체결 순서·호가·부분체결 미반영. 시간외 거래 자료 없음. 분배금 세금(제3자 사이트는 15.4% 원천징수로 설명, 미확인) 미반영. SGOV 대용 이자 0.
""")
w("""## 11. Muse에게 묻는 질문
1. **F 규칙(가장 중요):** 완성 전에도 +1% 매도가 작동합니까(기본안, 완성 0), 완성까지 쌓기만 합니까(사후안, 완성 1)? 또 Q_fixed 정의, '완성'=7층, 완성 후 추가 매수 여부, 1년 뒤 매도 규칙, '다음 눌림 신호'의 기준가·낙폭은 무엇입니까?
2. 표 2 시드: 지시문·파일 04는 100만원, 파일 02는 2,000만원입니다. 100만원을 본표로 한 것이 맞습니까?
3. 시간외: 파일 03의 '미발동'이 다음날 시가 스윕(stock6 D6)까지 끄는 뜻입니까?
4. 토스 1분봉 timestamp가 봉 종료 시각인지 공식 근거나 실측을 확인해 주세요.
5. 2025년 5원 분배(기준일 04-30)를 공시(SEIBro·운용사)에서 확인해 주세요. 맞으면 근거 파일과 기본안에 넣을까요?
6. 토스 일봉 자료와, 2026-04-27~04-29의 adjusted=True 샘플을 올려 주세요(현재 샘플은 04-30부터).
7. 2025-03-04 이후 5원 호가에 안 맞는 가격의 원인은 무엇입니까?
8. Muse가 쓴 다운로드 스크립트(파라미터명, toss_token_share 호출 방식)를 공유해 주세요.
9. 설계값(k 0.75, 25%, 100)을 stock6에서 그대로 가져온 처리가 맞습니까? 종목별 재산출 시 기준(000660 대비)을 어떻게 할까요?
""")
open(sys.argv[3], "w").write("\n".join(L))
