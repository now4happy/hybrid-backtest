import numpy as np, v30
from v30 import P, Sim, Day

def day(closes, date="20260301", sma=None, bear=(), bull=(), op=None):
    d = Day(); n = len(closes)
    d.date = date; d.c = np.array(closes, float); d.o = d.c.copy() if op is None else np.array(op, float)
    d.h = np.maximum(d.o, d.c); d.l = np.minimum(d.o, d.c); d.hm = np.arange(n)
    d.bear = np.array([i in bear for i in range(n)]); d.bull = np.array([i in bull for i in range(n)])
    d.i = 0; d.last = n - 2; d.am = []; d.sma = sma
    return d

def sim(**kw):
    s = Sim(P(seed=100_000_000, tax=False, **kw), True, True); s.date = "20260301"; return s

def ok(name, cond):
    assert cond, name; print("PASS", name)

s = sim(); s.decide(day([10000]*3), None)
ok("최초 진입 수량=floor(11,400,000/10000)", s.stack == [[10000, 1140]])
ok("환류: 현금 = 시드 - Q*P*1.0007", abs(s.cash - (1e8 - 1140*10000*1.0007)) < 1e-4)
s.decide(day([9901]*3), None); ok("데드존 -0.99% 매수 없음", len(s.stack) == 1)
s.decide(day([9900]*3), None); ok("1층 -1% 매수", len(s.stack) == 2 and s.stack[0][0] == 9900)
s.decide(day([9703]*3), None); ok("2층에서 -1.99% 매수 없음", len(s.stack) == 2)
s.decide(day([9700]*3), None); ok("2층 -2% 매수", len(s.stack) == 3)
s = sim(); s.decide(day([10000,10000,10050,10060], bear=(0,1)), None)
ok("HA 음봉 대기 후 다음 봉 시가 체결", s.log[0][4] == 10060)
s = sim(); s.decide(day([10000]*5, bear=(0,1,2,3)), None); ok("HA 만료", not s.stack and s.st["ha_expired"] == 1)
s = sim(); s.stack=[[10000,10]]; s.decide(day([10100,10090,10090], bull=(0,)), None)
ok("강한 양봉 유예 뒤 +1% 미달 취소", s.stack and s.st["sell_cancel"] == 1)
s = sim(); s.stack=[[10000,10],[10300,10],[10050,10]]; s.decide(day([10200]*3), None)
ok("T-1h: +1% 층만 일괄 매도, lps 갱신", s.stack == [[10300,10]] and s.lps == 10200)
s.decide(day([10150]*3), None); ok("Anchor: buy_ref=min(L1,lps) → 10150 은 -1% 아님", len(s.stack) == 1)
s.decide(day([10098]*3), None); ok("lps 10200 의 -1% 에서 매수", len(s.stack) == 2)
s = sim(); s.stack=[[10000,10],[10500,10]]; s.sweep(10399, None); ok("+4% 미달", len(s.stack)==2)
s.sweep(10400, None); ok("층별 +4% 만 매도", s.stack == [[10500,10]])
s.sweep(10000, 10920); ok("애프터 고가 도달 → 지정가 체결 후 졸업", not s.stack and s.log[-1][4] == 10920 and s.st["grads"]==1)
ok("단리 졸업: 총액<시드면 vault 0", s.vault == 0 or abs(s.core+s.safe+s.res-1e8) < 1e-4)
s = sim(); s.core += 5e6; s.stack=[[10000,1]]; s.sweep(10400,None)
ok("단리: 초과분 금고", abs(s.core+s.safe+s.res-1e8)<1e-4 and abs(s.vault-(5e6+10400*0.9993))<1e-4)
s = sim(mode="compound"); s.core += 5e6; s.stack=[[10000,1]]; s.sweep(10400,None)
ok("복리: 새 시드=총현금", s.vault == 0 and abs(s.active-(1.05e8+10400*0.9993))<1e-4)
s = sim()
for k,px in enumerate([700,600,500,400,300,200,100]): s.push(float(k and 0) + (1000-100*k), 1)
before=[a for a,_ in s.stack]; s.push(300.0, 1)
# before: L1=400 ... L7=1000
ok("병합 전 L1..L7", before == [400,500,600,700,800,900,1000])
ok("8번째: new,구L1, 구L2(500)+구L7(1000) 병합 후 가격순", [a for a,_ in s.stack] == [300,400,600,700,750,800,900] and s.stack[4][1]==2)
s = sim(vacuum=False); px=10000
for k in range(12):
    s.decide(day([px]*3), None); px = int(px*0.90)
ok("A8: 9회 매수 후 10번째부터 현금 부족 = 고갈 (손계산 일치)", s.st["buys"] == 9 and s.st["dep_cash"] == 3 and round(s.cash) == 6487563)
s = sim(cap=60.0); px=10000
for k in range(8):
    s.decide(day([px]*3), None); px = int(px*0.90)
ok("총액 캡 60% → 6회째 차단 기록", s.st["buys"] == 5 and s.st["dep_cap"] == 3)
for idle, sma, prev, want in [(5,9000,10000,1),(4,9000,10000,0),(5,9900,10000,0),(5,9000,9850,0),(5,None,10000,0)]:
    s = sim(); s.stack=[[10000,10],[10500,10],[11000,10]]; s.idle=idle
    s.decide(day([9850]*3, sma=sma), prev)
    ok(f"진공탈출(v2) idle={idle} sma={sma} prev={prev} → {want}", s.st["vac"] == want)
s = sim(); s.stack=[[9000000000,1]]; s.decide(day([200_000_000]*3), None)
ok("1주 미달은 고갈과 분리", s.st["unaffordable"]==1 and s.st["dep_days"]==0)
# ---- restart_v2 (A1, A4, A5, A6, A8, A9, X1, K12) ----
s = sim(); s.stack=[[10000,10]]; s.lps=10200; s.decide(day([9900]*3), None)
ok("A1 새 매수 뒤 lps 초기화", len(s.stack)==2 and s.lps is None)
s = sim(); s.stack=[[10000,10]]; s.decide(day([9900,9950,9890,9880], bear=(0,)), None)
ok("A9 눌림: 해제 첫 봉 미달이면 그날 취소", len(s.stack)==1 and s.st["buy_cancel"]==1)
s = sim(); s.decide(day([10000,10500,10500], bear=(0,)), None)
ok("A9 최초: 해제 때 재확인 없음, A8 P_ref=첫 판정가", s.stack==[[10500, int(11_400_000//10500)]] and s.log[-1][5]==10000)
s = sim(); s.stack=[[10000,10]]; s.decide(day([9800]*3), None)
ok("A8 눌림 수량=B//buy_ref (현재가 아님)", s.stack[0]==[9800, int(11_400_000//10000)])
s = sim(); s.core=11_500_000; s.res=20_000_000; s.decide(day([10000]*3), None)
ok("A6 매수 뒤 코어를 B_req 까지 선제 재충전", abs(s.core-11_400_000*1.0014)<1e-4)
s = sim(); s.stack=[[10000,10],[10500,10]]; s.idle=5
s.decide(day([9850,9950,9850], sma=9000, bear=(0,)), 10000)
ok("A5 진공: HA 대기 후 해제 봉 미달이면 취소", s.st["vac"]==0 and s.st["buy_cancel"]==1)
s = sim(); s.stack=[[10000,10],[10500,10]]; s.idle=5
s.decide(day([9850,9850,9870], sma=9000, bear=(0,)), 10000)
ok("A5 진공: 해제 봉 충족이면 매수, P_ref=min(직전,L1)", s.st["vac"]==1 and s.log[-1][5]==10000)
s = sim(); s.stack=[[10000,10]]; s.idle=5
s.decide(day([9900]*3, sma=9000), None)
ok("X1 직전 T-1h 없음: 눌림이 우선", s.st["dip"]==1 and s.st["vac"]==0)
def full(date, close, am=()):
    d = day([close]*3, date=date); d.am=list(am); return d
s = sim(); s.stack=[[10000,10],[20000,10]]
s.run([full("20260302",10000,[(10000,10400)]), full("20260303",10000), full("20260304",10000)])
ok("A4 애프터 체결은 다음 거래일 몫 (idle: 1,0,1)", s.idle==1 and s.st["sweep_sells"]==1)
s = sim(); s.stack=[[10000,10],[20000,10]]
s.run([full("20260302",10000,[(10000,10400)]), full("20260303",10000)])
ok("A4 다음 날까지만 돌리면 idle=0", s.idle==0)
s = sim(); s.run([full("20260302",10000,[(9000,9000)])])
ok("K12 시간외 봉에서는 매수 없음", s.st["buys"]==1 and all(l[2]!="B" or l[1]!="sweep_am" for l in s.log) and len(s.stack)==1)
print("ALL PASS")
