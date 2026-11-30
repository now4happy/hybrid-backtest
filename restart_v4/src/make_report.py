"""python3 make_report.py <data> <out>  -> ../REPORT.md, out/compare.csv, out/posthoc_raw/compare.csv (interaction.py 실행 뒤)"""
import sys
import pandas as pd
DATA, OUT = sys.argv[1:3]
K = ["code", "seed", "mode", "vacuum"]
NM = {"000660": "하이닉스", "005930": "삼성전자", "229200": "코스닥150"}
SD = {20_000_000: "2천만", 60_000_000: "6천만", 200_000_000: "2억"}
RULES = ("open", "reach", "through")
RUNS = (("K14", OUT, "K14 (v3 고정 명세)"), ("RAW", f"{OUT}/posthoc_raw", "내림 없음 (사후 설계 보조)"))
rd = lambda d, n: pd.read_csv(f"{d}/{n}.csv", dtype={"code": str, "date": str})
def sg(v, f):
    s = format(v, f)
    return s.lstrip("+-") if float(s.replace(",", "")) == 0 else s
span = lambda a, f: f"{sg(a.min(), f)} ~ {sg(a.max(), f)}"
tbl = lambda head, rows: "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])
cfg = lambda r: [NM[r.code], SD[r.seed], "단리" if r.mode == "simple" else "복리", "켬" if r.vacuum else "끔"]
I, C = {}, {}
for tag, d, _ in RUNS:
    I[tag] = rd(d, "interaction"); C[tag] = rd(d, "interaction_cases")
    R = rd(d, "results"); b = R[R.variant == "off"]
    x = R[R.variant != "off"].merge(b, on=K, suffixes=("", "_v2"))
    x["unfilled"] = x.buy_unfilled + x.sell_unfilled
    x["excluded"] = x.excluded_depletion | x.excluded_depletion_v2
    x["incomparable"] = x.seed_short | x.seed_short_v2
    x[["variant", *K, "buy_unfilled", "sell_unfilled", "unfilled", "final_v2", "final", "mdd_close_v2", "mdd_close", "mdd_minute_v2", "mdd_minute", "excluded", "incomparable"]].to_csv(f"{d}/compare.csv", index=False)
ok = lambda g: g[~g.excluded & ~g.incomparable]

def summary(tag):
    rows = []
    for r in RULES:
        g = I[tag][I[tag].rule == r]; c = ok(g)
        for v, name in (("off", "끔(v2)"), ("B", f"매수만 B-{r}"), ("S", f"매도만 S-{r}"), ("BS", f"동시 BS-{r}")):
            if v == "off" and r != "open": continue
            rows.append([name, g[f"buy_unf_{v}"].sum(), g[f"sell_unf_{v}"].sum(), (g[f"unf_{v}"] > 0).sum(),
                f"{((c[f'final_{v}'] - c.final_off).abs() > .5).sum()}/{len(c)}", span((c[f"final_{v}"] - c.final_off) / c.seed * 100, "+.3f"),
                span((c[f"mdd_close_{v}"] - c.mdd_close_off) * 100, "+.3f"), span((c[f"mdd_minute_{v}"] - c.mdd_minute_off) * 100, "+.3f")])
    return tbl(["변형", "매수 미체결(36개 합)", "매도 미체결", "미체결 있는 설정", "최종액 바뀐 설정", "최종액 변화(시드 대비 %p)", "종가 MDD 변화 %p", "분봉 MDD 변화 %p"], rows)

def itable():
    rows = []
    for tag, _, label in RUNS:
        for r in RULES:
            g = I[tag][I[tag].rule == r]; c = ok(g)
            n = lambda col, tol: f"{(c[col + '_I'].abs() > tol).sum()}/{len(c)}"
            rows.append([label, r, n("buy_unf", 0), n("sell_unf", 0), n("unf", 0), n("final", .5), span(c.final_I, "+,.0f"), span(c.final_I / c.seed * 100, "+.4f"), n("mdd_close", 1e-9), n("mdd_minute", 1e-9)])
    return tbl(["식", "규칙", "매수 미체결 다름", "매도 미체결 다름", "합 다름", "최종액 다름", "I 최종액(원) 최소~최대", "I (시드 대비 %p)", "종가 MDD 다름", "분봉 MDD 다름"], rows)

def ctable():
    rows = []
    q = lambda s: s.split("qty=")[1]
    for tag, _, label in RUNS:
        for key, g in C[tag].groupby(["rule", "code", "seed", "mode"], sort=False):
            r = g.iloc[0]
            assert (g.final_I - r.final_I).abs().max() < 1e-6 and (g.resid.abs() < .01).all() and r.S_events.count(";") == 0 and r.BS_events.count(";") == 0
            ev = r.S_events.split()
            assert ev[0] == "20261126" and r.BS_events.split()[0] == "20261126"
            qs, qb = int(q(r.S_events)), int(q(r.BS_events))
            rows.append([label, r.rule, NM[r.code], SD[r.seed], "복리" if r["mode"] == "compound" else "단리", len(g),
                         "미체결" if ev[1] == "unfilled" else "지정가 체결", qs, qb, f"{qb-qs:+d}", f"{r.final_I/(qb-qs):+.4f}",
                         sg(r.dS, "+,.0f"), sg(r.dBS_minus_dB, "+,.0f"), sg(r.final_I, "+,.0f")])
    return tbl(["식", "규칙", "종목", "시드", "모드", "설정 수(진공 켬/끔)", "20261126 매도 사건", "S 수량", "BS 수량", "수량 차", "1주당 효과(원)", "d(S)", "d(BS)-d(B)", "I(원)"], rows)

def money(g):
    return tbl(["종목", "시드", "모드", "진공", "미체결 매수/매도: B", "S", "BS", "최종 v2(원)", "d(B)", "d(S)", "d(BS)", "I"],
        [cfg(r) + [f"{r.buy_unf_B}/{r.sell_unf_B}", f"{r.buy_unf_S}/{r.sell_unf_S}", f"{r.buy_unf_BS}/{r.sell_unf_BS}", f"{r.final_off:,.0f}",
                   sg(r.final_B - r.final_off, "+,.0f"), sg(r.final_S - r.final_off, "+,.0f"), sg(r.final_BS - r.final_off, "+,.0f"), sg(r.final_I, "+,.0f")] for r in g.itertuples()])
def mdd(g):
    d = lambda r, a, v: sg((getattr(r, f"{a}_{v}") - getattr(r, f"{a}_off")) * 100, "+.3f")
    return tbl(["종목", "시드", "모드", "진공", "종가 MDD v2(%)", "d(B) %p", "d(S)", "d(BS)", "분봉 MDD v2(%)", "d(B) %p", "d(S)", "d(BS)"],
        [cfg(r) + [f"{r.mdd_close_off*100:.2f}", *[d(r, "mdd_close", v) for v in ("B", "S", "BS")], f"{r.mdd_minute_off*100:.2f}", *[d(r, "mdd_minute", v) for v in ("B", "S", "BS")]] for r in g.itertuples()])
def detail():
    out = []
    for tag, _, label in RUNS:
        for r in RULES:
            g = I[tag][(I[tag].rule == r) & ~I[tag].excluded]; c, n = g[~g.incomparable], g[g.incomparable]
            out.append(f"### {label} · {r} — 비교 가능 {len(c)}개 (고갈 제외 {int(I[tag][I[tag].rule == r].excluded.sum())}개)\n최종 평가액·미체결\n\n{money(c)}\n\nMDD\n\n{mdd(c)}\n\n#### 비교 불가 (1주 미달) {len(n)}개 — 위 표와 비교하지 않음\n{money(n)}\n\n{mdd(n)}")
    return "\n\n".join(out)

def events(d):
    E = rd(d, "limit_events"); E = E[E.fill.isna() & E.variant.str.startswith("BS-")]
    rows = []
    for k, g in E.groupby(["variant", "code", "date", "side", "order_kind", "hm", "limit", "conf_close", "o", "h", "l"]):
        v, c, dt, s, kind, hm, lim, cc, o, h, l = k
        rows.append([v, NM[c], dt, f"{'매수' if s=='B' else '매도'} {kind}", hm, f"{lim:,.2f}", f"{cc:,.0f}", f"{o:,.0f}", f"{h:,.0f}", f"{l:,.0f}", len(g)])
    return tbl(["변형", "종목", "날짜", "구분", "봉(HHMM)", "지정가", "확정봉 종가", "시가", "고가", "저가", "설정 수"], rows)

# 결론 문장의 근거를 코드로 확인 (어긋나면 생성 중단)
assert all(C[t].first_diff_vs_S.str.contains("'B'").all() for t in C)
n_cases = {t: len(C[t]) for t in C}
for t in C:
    c = ok(I[t])
    assert all((c[f"{a}_I"].abs() <= (0 if "unf" in a else 1e-9)).all() for a in ("buy_unf", "sell_unf", "unf", "mdd_close", "mdd_minute"))
    assert ((I[t].mdd_close_S - I[t].mdd_close_off).abs() <= 1e-9).all() and ((I[t].mdd_minute_S - I[t].mdd_minute_off).abs() <= 1e-9).all()
    assert (C[t].code == "229200").all() and (C[t]["mode"] == "compound").all() and not C[t].incomparable.any()
    assert (I[t][I[t].incomparable].final_I.abs() <= .5).all() and not I[t].excluded.any() and (I[t].groupby("rule").incomparable.sum() == 4).all()
    E = rd(dict((a, b) for a, b, _ in RUNS)[t], "limit_events"); es = E[(E.side == "S") & E.variant.str.match("^(S|BS)-")]
    assert (es.date == "20261126").all() and (es.code == "229200").all()
mx = max(C[t].final_I.abs().max() for t in C); mxp = max((C[t].final_I.abs() / C[t].seed * 100).max() for t in C)
def unf(t, r):
    g = I[t][I[t].rule == r]; return f"{r} 매수 {g.buy_unf_BS.sum()} / 매도 {g.sell_unf_BS.sum()}"

rep = f"""# REPORT — restart_v4 매수·매도 지정가 동시 모형 (방: 하이브리드 백테스트)

## 결론
1. 동시 모형(BS)의 미체결 합(36개 설정) — K14: {', '.join(unf('K14', r) for r in RULES)}. 내림 없음: {', '.join(unf('RAW', r) for r in RULES)}. **두 식 모두 미결(Q12)이라 어느 쪽도 확정값이 아니다.**
2. 비교 가능 32개 설정에서 미체결 건수와 종가·분봉 MDD 변화는 '매수만 + 매도만'의 합과 같았다 (두 식, 세 규칙). 매도만 켠 경우의 MDD 변화는 36개 전부 0이라, 동시 모형의 MDD 는 매수만 켠 결과와 같다.
3. **최종 평가액은 일부에서 합과 다르다.** K14 는 설정·규칙 조합 {n_cases['K14']}건, 내림 없음은 {n_cases['RAW']}건 (분모는 식마다 비교 가능 32설정×3규칙=96). 모두 코스닥150 복리이고, 크기는 최대 {mx:,.0f}원(시드 대비 최대 {mxp:.4f}%p)이다.
4. 다른 이유 (로그로 확인): 이 데이터의 매도 지정가 사건은 마지막 날(20261126) 코스닥150 매도 하나뿐이다. 매수 지정가를 켜면 복리 일부 설정에서 그날 파는 수량이 달라진다. 다름 사례에서 I = 1주당 효과 × (BS 수량 - S 수량)이고, 사건에서 다시 계산한 값과의 차이는 0.01원 미만이다.
5. 따라서 '차이가 작다'를 일반 성질로 읽으면 안 된다. 매도 지정가의 영향이 마지막 날에만 있어, 매도 미체결 뒤의 경로가 매수와 간섭하는 경우는 이 데이터로 확인할 수 없다 (합성시험에서는 간섭 경로가 생길 수 있음을 확인).
6. 고갈 1회 이상: 두 식의 10개 모형 모두 0. 1주 미달 비교 불가: 모든 모형에서 같은 4개. MDD 는 숫자만이며 순위·추천 없음. 한국장 이식판의 약 13개월 표본 내 숫자이고 원작 재현·실전 성과 근거가 아니다.

## 1. 설계
- v3 고정 명세(K14~K17)를 바꾸지 않았다. 엔진 `v30.py` 는 v3 와 바이트 동일하고, 기존 인자 `buy_limit`·`sell_limit` 을 함께 지정했다.
- 동시 변형 BS-open / BS-reach / BS-through 는 양쪽에 같은 규칙을 쓴다. 규칙이 서로 다른 교차 조합 6개는 돌리지 않았다.
- d(X) = X - 끔(v2). 상호작용 I = d(BS) - [d(B) + d(S)]. '다름' 기준은 실행 전에 고정했다 (docs/CRITERIA_V4.md: 건수 I≠0, 최종액 |I|>0.5원, MDD |I|>1e-9). 이 기준은 v2·v3 결과를 알고 정한 것이다.
- MDD 는 최댓값 지표라 일반적으로 변화량이 더해진다는 보장이 없다. 이번에 합과 같은 것은 d(S) 의 MDD 가 0이고 d(BS)=d(B) 였기 때문이다.
- '내림 없음'은 v3 에서 결과를 본 뒤 설계한 보조 식이다. K14 의 호가 내림·올림은 원작 코드에 없는 한국장 이식 가정이다.
- 원작의 25초는 취소를 시도하는 시점이고 55초에 종료 취급한다 (d6e7bda 2085~2118행). 체결 기한이 아니며, 1분봉으로는 그 구간의 체결을 판별할 수 없다.

## 2. 네 가지 나란히 — 요약
변화 범위는 비교 가능 설정만. 미체결은 36개 전체 합. 범위는 우열 비교용이 아니다.

### K14 (v3 고정 명세, 미결)
{summary('K14')}

### 내림 없음 (사후 설계 보조, 미결)
{summary('RAW')}

## 3. 합친 효과 vs 따로 잰 것의 합
{itable()}

- 비교 불가 4개 설정은 위 수에 넣지 않았다. 이 4개의 최종액 I 도 0.5원 이내다 (표는 5장).

### 최종액이 합과 다른 사례 전체
{ctable()}

- 1주당 효과: 미체결은 (마지막 날 정규장 종가 - 매도 시가×(1-0.0007)), 지정가 체결은 (지정가 - 시가)×(1-0.0007). 코스닥150 은 모형상 매도세 0.
- 로그상 BS 와 S 의 체결은 그 전의 매수 시점부터 이미 갈려 있다 (out/interaction_cases.csv 의 first_diff 열). 수량 차이는 그 뒤 마지막 날까지의 경로 결과다. 수량 차이를 개별 매수 사건별로 분해하지는 않았다.
- 같은 코스닥150 복리라도 표에 없는 조합은 I 가 0.5원 이내다.

## 4. 동시 모형의 미체결 사건 (설정 중복은 '설정 수')
### K14
{events(OUT)}

### 내림 없음
{events(OUT + '/posthoc_raw')}

## 5. 설정별 나란히 표
금액 단위 원, MDD 변화 단위 %p. 미체결 칸은 '매수/매도' 건수.

{detail()}

## 6. 미확인
- 분봉이 수정주가인지, 격자 밖 가격의 원인 (Q12 는 Muse 확인 중. 이번에 그 결과 파일은 읽지 않았다). Muse 가 확인한 격자 이탈 비율: 000660 17.1%, 005930 35.6%, 229200 46.4%.
- 25~55초 안의 실제 체결, 호가·스프레드·대기 순번·체결 가능 수량·부분체결 (Q14, Muse 조사 중).
- 교차 규칙 조합, 민감도 180·스윕 2,592 에 대한 지정가(단독·동시) 영향.
- 원작의 SGOV 선매도·발주 예외 재시도의 영향, 원작 코드 실행, #426 원문 글자 대조, A2 즉시 경로 기준가.
- 매도 지정가의 효과가 기간 중간에 생길 때의 상호작용.

## 7. Muse에게 묻는 질문
- Q15: 매수·매도에 서로 다른 체결 규칙을 쓰는 교차 조합 6개도 돌릴까? 제안: 지금은 보류. 매도 사건이 마지막 날 하나뿐이라 새로 확인할 수 있는 것이 제한적일 것으로 본다 (돌리지 않았으므로 추정).
- Q16: Q12 확인 뒤 원주가를 다시 받게 되면, 같은 명세로 v2 기준선부터 v4 까지 다시 돌릴까? 제안: 다시 돌린다. 가격이 바뀌면 체결 경로와 위의 수치가 모두 달라질 수 있어 지금 수치를 이어 쓰지 않는 안.

## 8. 후속 제안
설정 선택은 Q12 결과 뒤로 미룬다. 규칙 변경의 항목별 영향 측정은 여전히 미결이다.
"""
open(f"{OUT}/../REPORT.md", "w").write(rep)
