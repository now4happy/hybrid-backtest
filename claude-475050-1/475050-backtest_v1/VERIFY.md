방: 하이브리드 백테스트

# VERIFY — 475050 백테스트 v1 (Claude 자체 검증. Muse·세라핀 검증 전)

## 결론
아래 '실행' 항목은 통과. 토스 일봉 대조, 다운로드 스크립트, stock6 원본 회귀 2종은 미실행.

## 실행
| 검증 | 결과 | 로그 |
|---|---|---|
| 데이터 SHA256 | 지시값과 일치 | out/data_validation.json |
| CRITERIA_LOCK (CRITERIA.md, config, v30.py, v50.py) | 실행 후 4/4 OK | 아래 해시 |
| v30.py = stock6 잠금 해시, v50.py = 저장소 파일과 cmp 동일 | 확인 | - |
| 합성 시험 v30 / v31 / v40 / v50 | PASS 39 / 25 / 22 / 22 (합 108) | out/log_test_v*.txt |
| 신규 합성 시험(라벨 변환, F 규칙, 가짜 종목 TEST01) | PASS 11 | out/log_test_pipeline.txt |
| 회귀 v50(확장 끔)=v30, 이번 토스 데이터 | 96건, 불일치 0 | out/regression_log.txt |
| 원장 대조(엔진 import 없이 CSV+거래 로그로 재계산) | design 72, table2 108, tower 54, 10F 기본안 F 24 곡선 + 요약·격자 일치 + 매수보유 4, 사후안 F 규칙 24. FAIL 0 | out/verify_ledger_log.txt |
| 재실행 비교(같은 환경, run.py + 사후안) | CSV 23개, 차이 0 | out/rerun_compare.txt |
| stock6 겹치는 구간 대조 | 라벨 113/117, 마감가 261/261, 재실행 36설정 | out/crosscheck_log.txt, crosscheck_stock6.csv |

원장 대조의 범위: 격자 4,608x2 는 설계안 72행만 원장과 연결해 확인(나머지 격자 행은 재실행 비교만). 민감도 CSV, 10F 합산 곡선·MDD, 사후안 평가액 곡선은 독립 재계산하지 않음. 대조는 체결가가 당일 저가~고가 안인지까지만 보며, 판정 규칙(트리거·HA)을 다시 계산하지 않음.

## 미실행 / 미확인
- 토스 일봉 API 종가 대조: 미실행.
- src/fetch_toss.py: 미실행·미검증.
- stock6 regress.py(restart_v4 results.csv 대조), verify_v50.py: 미실행 (키움 원본 분봉이 저장소에 없음. verify.py 로 대신함).
- 배당락일(04-29) 전후의 adjusted 경계: 샘플이 04-30 12:11 부터라 미확인.
- 2025년 5원 분배: 제3자 사이트만 확인, 공시 원문 미확인.
- 토스 봉 라벨 의미, 5원 호가 밖 가격의 원인: 미확인.
- 독립 검증(Muse·세라핀): 아직 없음.

## 실행 중 수정 기록
- verify.py: 첫 판은 매도세 0 만 가정 → 가짜 종목(주식) 시험에서 FAIL 244 → 비ETF 매도세 반영 후 통과. 475050(ETF) 대조는 수정 전후 FAIL 0. 엔진·결과 CSV 변경 없음.
- test_pipeline.py: 실패 출력 flush 추가.
- 기준 잠금: 전략 실행 전에 F2b 를 추가해 1회 다시 잠금. 최종 잠금과 run_start 는 같은 초(12:28:06Z)로 기록됨. 한 명령 안에서 잠금 다음에 실행했음. 이후 기준 변경 없음.
- 10F 사후 보조안(src/tenf_posthoc.py)은 결과를 본 뒤 추가. 잠근 기준 밖.
- crosscheck_stock6.csv: 처음 일회성 코드로 만든 뒤 스크립트로 다시 생성. 수치 차이 0, 부동소수 표기만 다름.
- 2025 분배금 확인용 웹 검색 1회, 페이지 1회 열람.

## 환경
- Python 3.13.18, numpy 2.5.3, pandas 3.0.5
- 저장소 now4happy/hybrid-backtest 읽기 전용 clone, HEAD 200bf080490d7bf492579cafddb7ebf8895ad41a. 수정·푸시·배포 없음. 실주문 코드 없음, 토스 API 호출·토큰 발급 없음.
- run_start 2026-11-30T12:28:06Z run_end 2026-11-30T12:29:48Z / locked 2026-11-30T12:28:06Z

## 재현 (data = 475050 1분봉 CSV, 저장소의 data/toss_minute)
```
sha256sum -c CRITERIA_LOCK.sha256
python3 src/validate.py config/475050.json <data> out <summary.json>
python3 src/run.py config/475050.json <data> out
python3 src/tenf_posthoc.py config/475050.json <data> out
python3 src/regress_toss.py config/475050.json <data>
python3 src/verify.py config/475050.json <data> out
python3 src/crosscheck_stock6.py config/475050.json <data> out <repo>/stock6_v1/out
python3 src/make_report.py config/475050.json out REPORT.md
(cd src && python3 test_v30.py && python3 test_v31.py && python3 test_v40.py && python3 test_v50.py && python3 test_pipeline.py)
```

## 해시
근거 파일
```
111a57a247c43caa570960c7d859a5b810c1c1a4df0d4346282312646d07845c  01_475050-facts.md
8f76ea337ab18b31cea688580f74538613b2c4f0163c34a0982548cbe949ae67  02_originator-table2-format.md
ce90b0867bfe7fa7c9c4fe0b7de250acb7154bd0f5c4d8e080b666b12f839b43  03_stock6-engine-reuse.md
bc99f2db6b9eb9f24797633d797ab4935099418182f0fc428c7ce489e3cf4ba3  04_10f-and-multi-symbol.md
```
잠금
```
036e88e850c83f78b42fc2b4d17d09cb9e7b4d9064f226e75b4735ce92b47edd  docs/CRITERIA.md
0745191aeeec6f9946ee9faef8a4dc2314b43d86310a6f989c6739559a27d070  config/475050.json
9aad3e82e279ff51eaeb60fc524af377f11d849c7188392a9ae24bbceaeb9320  src/v30.py
efd04a0b1f3e6524223b618721461ba7ddba894935ec39bed9fa5c89684001dc  src/v50.py
```
코드·문서·결과
```
c75ea3e40abe24dfa8138de3b94a83cc9b6f72d999d0864873eed0d2cda8351a  REPORT.md
03d61a254e46b6d9fdd6f8f597ddabe819cf709e20a1cf1286659ee1c6cb058b  src/common.py
6f3fe6fcd6469eadacb8d73790a9edc14abcf4da17f1cf643dcf105246145fed  src/convert.py
716ab28ac7ffaab8a8246a2f01db5a9648bb2bad54b2c164123da5cef0ffc063  src/crosscheck_stock6.py
3a2931e24ce9765816d87fa43571eb92ccec5d2fb9ab318f4868116e29c8366a  src/fetch_toss.py
d5d07bc4a2ff9e6e1f9b20ff469def8f296de8fb1b52627683383a9f4d028efe  src/make_report.py
06736e42a220d5e71e3d9f3b08490510c350c17b82d32b96dcd34ae79e5c7f71  src/regress_toss.py
8bf4e83570e9c8fdc9f61dafd66014fc451a06e36bddd4d6fc30de97ee910746  src/run.py
8f60bb4b06b67fd71b0859a94ae004f34e93efb8f5ab1ac46676781ff9d4ddd0  src/tenf.py
d33f4308994c69340f6cc54592d8189eaee37003dec8ac65695f94f0ab1f5a7a  src/tenf_posthoc.py
8693fb3e77a8d0557fa8c8aa3a9bd6d0b125d477daa9b87f2d8f47cc5ab75793  src/test_pipeline.py
9bc8b51801fb1895b8582efe26b5de24c816ce47f8b2426a0d1e9a619797709b  src/test_v30.py
562e024ff87083306454ab2ad720037eeef94326c8f0251d50b7c27af5658f53  src/test_v31.py
d785c541b17e7f7bceb348258a584205e257cf695d0ecc188f55f3386ac91a3c  src/test_v40.py
9c5c3a2e470279ba0c84f7f3019230c7399be372fec946ebabe4a93f05e8997d  src/test_v50.py
9aad3e82e279ff51eaeb60fc524af377f11d849c7188392a9ae24bbceaeb9320  src/v30.py
efd04a0b1f3e6524223b618721461ba7ddba894935ec39bed9fa5c89684001dc  src/v50.py
7e56894ccf6a6dcd46f909cdda8033630730d259e721f66db1dabffde592fff6  src/validate.py
2ace54de505d957db31097bcfc08a707d2ded7526e555318c27aa4e2cb90ab52  src/verify.py
036e88e850c83f78b42fc2b4d17d09cb9e7b4d9064f226e75b4735ce92b47edd  docs/CRITERIA.md
eb9635b9ed13a4c5b783d4e420bf3ea4959787a2a0d334bf929831d8ec768bc0  docs/CRITERIA_stock6_ref.md
ea5e6b9c77c7662c1b9cbf2a914e8d215e4a4c54677ed41e7372670079d86bd8  docs/KR_SPEC.md
43889f015ac1713c7d2a87cc04e973e46baff3b9c286f89a746af82605d1caf4  docs/LIMIT_SPEC.md
9e074e4e861edfe2d6216258d21c51177e191f6e034d110ae21578f015354f4b  docs/RULES.md
de89abc038c55f8c5f1912371cd1a14392ffeef76d1730787c468c7c6a4c0abe  out/buyhold.csv
eea682d60d5b9c5da3ea780f18d9424812ce26e8c80872cef2965a6ead5a9916  out/crosscheck_log.txt
4b9b3ef45fab67134f1db401b0d6acfa39f8f7f8bf45893f94d7ffce16adf6a2  out/crosscheck_stock6.csv
c16b160eb9b05fe46b5eec6dc1faf3b0dcab5e407109d5d4e095ef5314aee13c  out/daily_close_from_1m.csv
1bf41e3647c259eda3ce90ca6b5121e2560adeda53ccb1e7a4bfdd32a5a560e6  out/data_validation.json
1daca9061a4f4013104754a6f6dd3e088b478b0edae25a95428d9d8c9a614b71  out/design.csv
75636713cca2b9f3020fd235a1738ccc8cf7f9a4c8a3930676203bf5e8800f79  out/design_equity.csv
86d7ba397e5918952ad51b5b66e902664b1b3f223668ff2546cb2766bd53037b  out/design_trades.csv
d6bea2e268870f610d37c471c86861d133576503bf57dd559af25618ac2f380b  out/dividends.csv
2f0f521e9594264c66fdfec2d560c61e4061674ca1d1557df880e69c206302dc  out/grid.csv
d3c072784b3f2f9db0341292f95690ad791cd4eed0b724eaca29aa3df125e11c  out/log_test_pipeline.txt
106f833d6e3ce63e089bf8727fcdac46ef8f7230675dc443fbbe1b380311eb14  out/log_test_v30.txt
6c4a38b9f8773d909b2eb77860149326746ac3e3d39ae2dafd57b7abadb357ca  out/log_test_v31.txt
df36e8c1a1d7b6da4b95c04ef4be2700a69d83974d550ebc2284c1305882097a  out/log_test_v40.txt
d6fa7a8b451cb4f2bcce366a0dc98e47ecb9a78de822b931462dcc284fea3531  out/log_test_v50.txt
603df80840438788e979d852276634d9a7b4414e2296502be140edb6e83045d7  out/posthoc_tenf_equity.csv
eb3d55b90b98422d356a971bbc21c292721081d032afe4c3e05628dd99d6d67a  out/posthoc_tenf_f.csv
7c7fb86fb8710ea0c16306d62b7f52237b0fb428733eddb062eccfb02f7e4798  out/posthoc_tenf_summary.csv
275ed6141f928232ac92228ebd7fe99f5f5cdbe1eb42670ba88b973f210ed10e  out/posthoc_tenf_trades.csv
d0cda1dea049f14feea7dcc22027f904dc70c354c47cc079c751cd57bffb9884  out/regression_log.txt
c03b672fcc0f3f5d6cf7c6fd53515c1e8556c905a36e2a8f7b42ad885be8a0f7  out/rerun_compare.txt
17091bbe34cf243f0d583e7ce140bb4a32b1a53991ec5513f024e616d542e48b  out/run_log.txt
6f85fca94660bf5cf9f03d40ddac64adedfde16739a808f3675ac306a65dd129  out/run_time.txt
aa54a1e383de6d5cccaeb59f7665f84e3a0f0d22eb4478bc06f47c9be27b28e2  out/sensitivity.csv
6e029e7b02bbd76aa4d8ae77a85b07e0cdcfa50866595629ec6463d359959d3a  out/sensitivity_10f.csv
3f35c3f51e2819288f91e0c64792a4e4f343aa7ca7c9bcaf97e3dd647678e7b9  out/table2.csv
d1cf3313e0e2a83ee20e637d1242039e5fae156b42b85053248dc82465e54f5d  out/table2_equity.csv
d42a1655629b3a08e00fc9aaabbfd2084991d6f48749da1357adde44ca598196  out/table2_trades.csv
1a13d4e214dd59c5afbd329ac827981dafe08320842c7c821eeee285e0439a76  out/tenf_equity.csv
45e14083690a984dd8cec3a214ee5ca0fea52a1623752ec6d05ec4c300edc248  out/tenf_f.csv
d591e61be3ef2567f3fde28c2efcd052839fdc903520e58041175b9db3fca8ba  out/tenf_f_equity.csv
571ed69c045b6e985764899080a43f88e5e0e48d1ff321167957a9c2f44005f8  out/tenf_summary.csv
e63204d73dc7d4f1d5fec9bbe501507d94f25f5750f0daf80324f0b4a78ec0df  out/tenf_trades.csv
1e952782034ec88a34b42944dfecad692e44f03ca1af24e6ecd83e826f5a38c1  out/tower.csv
af396a48a71fe75f68dc6751eaec407375eff7cb6b55bed706c12ca65145465f  out/tower_equity.csv
4ac612f1ab02f39171f34e680e14b8ade3cc0f31b53be010be2032a99a48778f  out/tower_trades.csv
98fbb8aa7e686e2200dd22d78c70caac9ae41d831cc34abdbf8b040541c2d89a  out/validate_log.txt
09dc1703bd3ae1fb36955192e215147e191a98864a8ccfa375034dd2ab15497b  out/verify_ledger_log.txt
```

## Muse에게 묻는 질문
REPORT.md §11 의 9개 항목. 가장 중요한 것은 1번(F 규칙: 완성 전 매도 여부).
