# 운석 낙하(Meteor) 원소술사 — 현재 장비 및 AI 공용 인계서

- 기준: 2026-12-22 11:52 KST (`별똥별의 관`·`장갑`·`무기`·`중심점` 4부위 제작 및 변성 완료 반영)
- 게임: 디아블로 4 시즌 16, 레벨 70 원소술사
- 참조 빌드: `infinitybuilds.gg/ko/builds/nC720zZu5b` (크리티컬딜러 운석 낙하, `v-mxf2xyhi-cyxfc`)
- 구상 번개 정본 `BALL_LIGHTNING_BUILD_PROFILE.md`와 별도 관리.

## 1. 스킬 코드 (`IB1.skills`)
```text
IB1.skills.AXicHY1Lc4IwAIT_C-fihLd6CyAqD1EKaLl0AkSIYGgJAtLpfy_2tvvtzu4P13Nr4Y0r0B1zay6XuTeuQ-ksWUXqms02qxFj-_yFmjbDLW5nyDBiDZ2ZoL4qJaIU17OtSY9nkKMOxbhl5L8jLaSFsNBkRRZ58Vb1uYry10abcesfjpHudU3olVDSPdMHqXO2KIq58a_njBqaCKbkoaQz7FFLEO1m3PP38SqOz5Lw2XO8ZnOIXlwEosoL85cYArAWtIT7feO-0LNu0GsNUpJpCVqZjQ03-_CanDsvbZZmf2HxB4iam3FCzPD5xxNbwmXI7UvoJYe7QhWh7FIcg0NZjElKj_tp8q3uRpSL8ClozrItj0Ctjm0Q97otQ-3ZYgfvPT2onKNfGK38TYZqG1SqjS2pgN-BAiMSkU0IAtH3jGBzInC1-2ZqtwmG0E6j-hGAsA8scwrdR4oCkByHWItD7BoW2QGFXsqBnFTpHeyqOrats30nWBZshZ9C_hC-L9t4ojRzrfJ0h_zKMw3kmatSokFK_QKrRkpkY1fo9CuC5gRdT89W7gjPH4ZSHO5fH95Wg8VSn0YnGV3PB4Mm7hPflWCdmdvBKSVb15rdg0WOovtV9anqfg5XwAD5PgKlR8-ZFCrXEThpAbnfPz_qxOY
```

## 2. 현재 준비 · 제작 완료 장비 (실제 스크린샷 확인 기준)

| 부위 | 장비 | 위력 | 품질 | 상태 및 핵심 옵션 |
|---|---|---:|---:|---|
| 투구 | 별똥별의 관 (고유) | 850 | 36 | **변성 완료(`품질 +11`)**, 지능 +114(+보석 120), **최대 자원 +15**, **재감 14.0%**(마부·명품화), **운석 낙하 +4**, 최대 생명력 +1,866(담금질), 고유 98%[x] |
| 가슴 | 거짓된 죽음의 수의 ★ (1순위) / 티리엘의 권능 ★ (생존) | 900 | 25 | 기존 보유 신화 공용 (`거짓 수의`: 모든 능력치 +200, 방어 기술 +4 / `티리엘`: 총 지능 +437, 피감 20%) |
| 장갑 | 이글거리는 충격의 특출한 장갑 ★ | 900 | 25 | **변성 완료(`모든 능력치 +96`)**, 지능 +204, **극확 +14.9%**(마부·명품화), 극피 x46%, **★화염 x36%**, 극피 +61%(담금질), **이글거리는 충격 119.0%** |
| 바지 | 얼음심장 브레이스 ★ (재감 10%) / 전설(`과열` 후보) | 900 | 25 | 기존 `얼음심장` 재감 10% 공용 가능 (단, 투구·바지 `율오움` 룬 중복 시 한쪽 교체 필요) |
| 장화 | 에수의 가보 | 850 | 25 | 기존 보유 공용 (이속 기반 극확) |
| 목걸이 | 지속되는 적대적인 인장 (기존 재활용) | 900 | 30 | 변성 완료, 모든 기술 +4, 극피 x49%, 자감 12.9%, **탈 라샤 +1**, 지속 55.5%[x] (예비: `범람의 역저주의 호신부 ★★` ★지능+225·★화염x30%) |
| 반지 1 | 별 없는 하늘의 반지 (신화) | 900 | 32 | 기존 보유 종결 (공속 +18.2%, 재감 7.9%, 피해 50%[x]·자감 50%[x]) |
| 반지 2 | 녹아내린 가락지 (신화) | 900 | 25 | **변성 완료(`모든 기술 +4` 만땅!)**, 지능 +151, 극피 x31%, 취약 x18%, **쌍재감 `14.0%`(마부·명품화)+`7.5%`(담금질)**, 고유 `104%[x]/78%[x]/공속50%[+]`, 모저 +250 |
| 무기 | 연소의 강타 곤봉 ★ | 900 | 25 | **변성 완료(`파괴 불가`)**, 2,330 DPS, ★무공 +235, 지능 +188, **극피 x40%**(마부·명품화), 화염 x13%, **공속 +9.9%**(담금질), 탈 라샤 +8.0%[x], **연소의 위상 91.0%**, 루비 x24% |
| 중심점 | 폭발하는 녹아내린 연꽃 ★★ | 900 | 25 | **변성 완료(`극확 상급 ★ 승격`)**, 2,330 DPS, ★무공 +215, 최생 +2,630, 모든피해 x9%, **극확 +17.0%**, **공속 +9.9%**(담금질), 하바칼바 +7%[x], **폭발하는 위상 97%[x]**, 루비 x24% |

## 3. 현재 장착 영물 (2026-12-22 12:01 KST 실제 스크린샷 확인)
- **문장**: `능숙의 집중하는 호라드림 문장` (850, 6칸+1, `극대화 피해 21.0%[x]`, `탈 라샤 공격력 +10.0%[x]`)
- **하바칼바의 가마솥 (3/5)**:
  - `가마솥의 포바` (850, **숙련 기술 +3**, 저항 +2,166 번개)
  - `가마솥의 믈로르` (850, **최대 자원 +15**, 저항 +2,008 화염)
  - `가마솥의 린타` (850, **이동 속도 +16%**, 기절 확률 +3.0%)
- **탈 라샤의 삼도 (4/5 — 부적 3종 + 목걸이 `탈 라샤 +1`)**:
  - `삼중의 믈로르` (850, 모든 능력치 +67, 처치 경험치 +6%)
  - `삼중의 린타 ★` (900, ★화염 피해 +4,375, 이동 불가 +3.5%)
  - `삼중의 페르` (850, **방화 기술 +2**, 처치 경험치 +3%)
- **참고 원본(`nC720zZu5b` 장비 탭) 확인 내역**: 가슴 `무한의 의복`, 장갑 `이글거리는 충격`, 바지 `과열`, 장화 `에수의 가보`, 무기 `연소의 위상`, 중심점 `폭발하는 위상`, 반지 `아마겟돈의 위상` / `꿰뚫는 정전기의 위상`, 룬어 `율+라크` · `포크+옴`.
- **향후 업그레이드**: `가마솥의 페르` · `가마솥의 베루` 추가 파밍(5세트 `200%[x]` 과열) 또는 `다이아몬드 정신의 문장` 파밍.


## 4. 원본 참조 코드 전체 (`nC720zZu5b` — Gear / Paragon / Talisman)
- **IB1.gear**:
```text
IB1.gear.AXic7Vpdi9tGFP0rwc-rRZLtzWbfSqEQ6AeU0oeUUMbSyJ54NKPMjLzrhIUtXcJSWpKHLllKQvPShtAUttltyUOh_8d2_kPvjPwhy3Jsy3I2hT5kI8sz587ce8-5VyPfr3Qqe85WpYlCXNmr-LXKVkWhBlw2MRLwwaNIyps-3JBceFhgfVNiJDmDe86OHtJCjGEKHynpYLjhI4W-xEISM6a6Xd12tq_X6jXXcu-0O_4O8jWG8Cp79yuSKG2YsIAworqNmFBfbjebMMJcw3fsw-uufe9WXG_AzQ4SBDEFtztWeBC4B90WsbzuQeDBl0jfd213x3LAlvuF7e657q3K4VYlQl3KwS5YNBvb-wpMU67Hey0sFUxuE6athV3VIhoMFhaajesLy4yyYkbuxtjSrrBs27WICocjP00c2H95-eb0yeDp2TX417_4Uy8qCMgBlsakuTag5sqSds3yuABopCzCFKaUNDHzsNkpjQHScSE8YCAC38PEAFGJIV4CIwWx2FMiho8NzmL5mSBNwpZCP9zKXwslQdp0rW7n2J5vzEzPwx5hWGAeC-KZkSGCLwgW1ZTFuj1lMdnd1GbnLR22yWPIUEvDIkpN4oLbx9hu3l4yfpT7KIpGhudZQiLkIoWbWfMQeRrqNtzgXhsrnQdJRomYYQgP84kCouglyzaBP5x5fiqxknE4CLCnrAYSDUMAyEeYgBnEoClbPFZmBlgJkYT97HPR_hh3NCndevrmR4Qh-sFK7kt29gliMaI3_cn6k_tgfxxUHweYSdAAS5IwojiJbrIy7cwh4ZqUdwzykHFeLBUPv6YYcHwkujPcSyZY4wFjg3bdnqXg4Oll7_VR74_z_q8v-9_9eG3w14veqxeGkk-OB99-oykpI_Bm4gFzacF_KXzDb8fesQ5c_c0CEo-T2xNE-ShETTxeIXgym-P1ohmu4bXWptVhd7teUlZPFj9vqWuAD72iuNWJKXgGNWjKjLu7kD85uBCbBFZ1I2wFRKQRawURlUBMBqQZC2RYqXUKUFpETcCrzk4O-mRmmvRF6TgVjeUZyIMRA4ceH-sLomk2ppdrNppdwyJXtLhAPlg083RVnSEFokSGIFTQK9DhvrCyRk2EBXuMaKxHoP0W1CRwCWwk8UzXCGGqKtiHKfmIoPyvoh6wFTMlRz8aSGKnNishvYu_B48vl9eLRiwYrD6WemO2s5xsFK79SzFuqUq-FNK4MsBciKHOKEuHbYKeR7Z3VVg33GwsrtucQUYwf-ylOZXbFzHxwYVKkKBbWrGeDUk51fpKCd7gPE3wOQ25GTXVkDt2Xjfw-NHg5ExX_975Uf_iclOkLKsDD6HVCTEDR0YY-wsq2nyjGZi30mQ01gwdp0eGLG69YNdiQg2lpG0Wm0RKayiBihRihdOMrxbVqIxyOK6b1xYVaQAMMsB44KB0wm60A1gyNMtzPeQNQuHxepIXazYDU25JcXcfowie-leqzk5rH4GAzSnPOQ_Zg8fngwffF-joqzdW7OjHbbxSyGsnUcgQY7doN79AZXYLF-zp0u-6xapoqm1H01pdFC3vCSOXp6v2Djn5Wci7-QTO1v-mqeyNrmXfWLeOF-zyE5JZKJIaYF0qz3NVGR0AZE424tO1Hh5Y4InWX0EwnFbAYVDeaQB03jNa8ebh7_3zJ29Oz8xRwGpy4Sx5ALBZOr-7g63lDxjK5fvqHX3JeryBB_8NqkYZR3XlSkjpRwNJY6i7xlSeV9PCoXfjriAbZvc5mlHN6S96_5z3f_rNCMaz08Gz497r89WbDRs6l2LNhueLbFLvFG0ySqPg4lM8p6xjAI9z6vN9Bjixp_MLHDKH38UbhrlHh8X6m_9uC5Lv7OWVZKxGHtenCAdX1o60YLQOpQL2tUYctMjdMOXzrII4G1KQwelx__lJ79XP_YcnBaSjVv1fOtbsYO7gfUxNFEfvMsp-x1CaUEC-E8h4WPQ65wx5GqF4hO6V9JySdevVKUSev0pXBxTGFKsV5CGZkKYyOC6W94xlRXwIYRSrZAezevH8aPDgh_6jIk8p9vWJWGSdOQQw0cmFYNgTHDBuGIDb75fcXOXrxyJmij2pbagnWvj7g7IFosBBxtuVoRCnq2_hNIwPF75X0IMWv1boXxz3z36Bv-bNwuXR-_5aYd1T-PnrWAL56k82ynkbuuEXizOE3CqfqBv_mc9t_Vs7mOBzSj-PGd7o7522cpGLv5E9PPwXNbefsA
```
- **IB1.paragon**:
```text
IB1.paragon.AXicHZDHkqtKEET_RevbE9AgzOywGiQEEk7AhmhonIQTTsCN---PebvKkxlZUfX3MB--yT-HHNXp4fuA6cOfw4jifexQj_K22XVSoWHQ8M6Gtk_SPu13OKRo2N3vA8n8RgrUNGm1y6qc0x1gNCIv7Yfy_wz1RX2RXyx9pCGAz9eMGYR_O_rk8P33MJTj7-6yycqmHNd4Kis8fOX5nvh_3r1GYiGxhdMx3uGM-hI1445nUC8ZXNaiBMm6ZMluol8OCcgAct8FHQJ-Qxge_v3ZD1qrFv22CU2ZNKGF43H4KJozt3WCaJOxQT8KhHN1U18cScfPYRuUmgAlSicyK3k8XiyCHCFp3Rmxw2bIc2HJRND23suLbyLLeBhTWXq6RLHa-nT_HCp-kudZ5Tlz9dlshJuu6vEyQ0bnzyMTmurV3zy_fE8CSgLILNXHadwir7T14jrDQg4IDI9sOPmThR_39LQmHlg8dvQz21MY3jQfyaXivY6ze8Nl5JAVzCUvTJsPKurYkU3MWvWdu7EzN65GIekiVb29luzzkzzSi1dLA_2WKFetvUyhWGO6KgV5joWbLN0WJSy1iC8CsDadnqx84qK4vdsB5MjMQZ0V0dQRl71h2sXcvDMQxYTMEu_kw9rVUjx_oqOZKTY4qrF5AtiIYj_lXQi2n1lSywy86SYyTxpD0-o8XSu6ViZUAXl5WDPtulSP2mALz-vTf-qd5S65zBMe-_QeJ4ejh5ZVqvTe64_hUpCt7S3azy33M_-UjsSx37jL83yFAkwuWiRsbL4978ZxFusV8S0yi5o5xW2YFpWKuXcWXHXcuVFNjc0oAPISEokht1h81y71OEeYOq7E9bUE3lk6r_679uagBbfhZF6OPq8HzHndzKcoLaB_dqIcdee2Uzj2DZXVkJigqV7RtWobjIjN1RaTnm-aqWc6r_KfvimOHJ3fkkA8JxrUj95d-mm1d27vr9ieWYe1Ob_g2NH9vTvsFq24ZgM5blNJGuzsl2MohRwIJ0Bnjl1f2pcHbGVOX24IsSXRTxLk5VWcAoegpZi6WLT77uvgun0UYyXR0Bt9wvVZqahUvaUbC2JjBNBPOW8gSyoj0qmh2ZvEpSOYpunGcFwg8rZpNMinxzEae-TnXWBi_lRwDxhRd9aPYyfGGXZwRQ9svlBpuOpaLvrFg-TYp6FvhODWfGr0Ex4y2eVx45fyMQmSxqfbZcMJaUVspnU--2GFZGwxT1j9z8TDm85NxQTUFjLn3hrZseAH8xwo_PXEnR4qJ_C3ROhlTnZNTr2IicBbjABVZxZfhZ8WvAS2RQKfRaotAcw3WnQvRtTcD__-A0OrpZo
```
- **IB1.talisman**:
```text
IB1.talisman.AXic1VTBUoMwEP2XnAkDgbYz3BwP6sFTaw86HWYLoayGtCaBAZ3-uxush2qt3hwvTHjv7du8EPaVdSyLA7aBRrKMlSkLmIM1LR0otA1oAgoF1t6UBNqtKaSRhkArwW41YfHUS2rQWip6VdhJAkpwsJTG4qhJwiSMw1k6SQUXj09dOYXSe5iCZa_MovPNUVeo0Q3rFlVpw82GFOOaOH05E9HLfTtZE9iBQdCO4I43fSX6oUZeDH1VEAkeF5GY8ph6iUUkMpHcs33AdjCoLfWljrRd01iWPbDFIWZ-6aF8Ll0-p5B5lOZRTHbf8vEPPNWLr_ydxudW5hdNq0h5eBsL4ijJ-xMVR44J8fN4cmx2LZWq0MgFqWq2Ct7TXVQV9tJnfNCtUsF3j1Xw5zwDv1deH3I4n4ODUtw6cJaLaFc4_2VPqIy0SCpdyLHgnHQ0fEKlLKdb_mkTR6d2ZSQ4uuT_4OjO80eplqDa_3EffhfqdnA10vz4yc5PKj-YaMg0_GOqcQ_yZrRox9-IRwlH17D9_g3cqtAh
```
- **정복자 문양 ID (5종)**: `rare-019-dexterity-side`, `rare-010-dexterity-main`, `rare-004-intelligence-main`, `rare-int-generic`, `rare-008-willpower-side` (보드: `00`, `01`, `02`, `03`, `08`)
- **영물(Talisman)**: `다이아몬드 정신의 문장`, `하바칼바의 가마솥` 3부위 + `탈 라샤` 1부위 + `에사도라` 고유 부적 + `지옥불 횃불` 고유 부적 (`모능+20%`, `모저+20%`, `모든 기술+4`)
