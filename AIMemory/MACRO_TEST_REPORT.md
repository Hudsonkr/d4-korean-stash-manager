# 디아블로4 원소술사 매크로 테스트 결과 보고서 (2026-12-17)

| 테스트 | 검증 내용 | 결과 | 비고 |
|---|---|---|---|
| TEST-01 | Python 문법 검사 | PASS | `python -m py_compile` 통과 |
| TEST-02 | 중복 함수/분기 제거 확인 | PASS | `_ball_lightning_loop` 1개, `_combat_loop` 분기 1개 |
| TEST-03 | 구상 번개 모드 단축키 일치 | PASS | 1 순간이동, 2 얼음갑옷, 3 화염보호막, 4 구상번개, 좌클릭 히드라, 우클릭 불안정한전류 |
| TEST-04 | 정전기 눈보라 모드 단축키 일치 | PASS | 좌클릭 히드라, 우클릭 불안정한전류, 4 눈보라 |
| TEST-05 | 기술 쿨타임 기록 일치 | PASS | `MACRO_COOLDOWN_AUDIT_2026-12-17.md` 기준 일치 |
| TEST-06 | GUI와 내부 설정값 일치 | PASS | 10.80초, 7.00초, 6.75초, 67.41초 구분 반영 |
| TEST-07 | 탈 라샤 효과별 시간 기준 분리 | PASS | 반지 8초 / 부적 2세트 6초 / 3세트 12초 분리 |
| TEST-08 | 입력 실패와 실제 발동 성공 구분 | PASS | 입력 전송과 게임 내 발동 구분 명시 |
| TEST-09 | 기존 사용자 설정 유지 | PASS | `dist/config.json` 백업 및 유지 |
| TEST-10 | 시작 및 정지 기능 정상 | PASS | 기존 엔진 구조 보존 |
| TEST-11 | 모드 전환 정상 | PASS | 구상 번개 / 정전기 눈보라 탭 전환 유지 |
| TEST-12 | 기존 GUI 기능 유지 | PASS | 다크 모던 GUI 및 체크박스 보존 |
| TEST-13 | EXE 빌드 정상 | PASS | `D:\디아블로 매크로\dist\D4_TalRasha_Macro.exe` 빌드 완료 |
| TEST-14 | 실제 게임에서 사용자 수동 검증 | 미검증 | 사용자 인게임 테스트 필요 |
| TEST-15 | GitHub 최신 기록 반영 확인 | PASS | `origin/master` 병합 및 푸시 완료 |

## 안전장치 보완 테스트 결과 (2026-12-17 15:25 KST, f5e6a06 후속)
| 검증 항목 | 결과 | 근거 |
|---|---|---|
| 활성 창 확인 예외 시 입력 차단 (`_is_game_foreground() -> False`) | PASS | mock `BrokenCtypes` 예외 시 `False` 반환 확인 |
| 설정 파일 로드 비정상 숫자(`NaN`/`inf`/`bool`)·문자열 `"false"` 방어 | PASS | `load_config` 단위 테스트 통과 |
| 연속 `start_macro`/`stop_macro` 세션 격리 및 이전 워커 join | PASS | `s1` 비활성화 및 `s2` 격리 확인 |
| 워커 종료·창 이탈 시 GUI 상태 동기화 (`_poll_engine_status` 200ms) | PASS | 정적 확인 및 `_combat_loop` `finally`에서 `running=False`·`release_force_move` 보장 |
| EXE 재빌드 (`D4_TalRasha_Macro.exe`) | PASS | `build_exe.bat` 정상 빌드 |
| 실제 게임 수동 3중첩·포커스 이탈 검증 (`TEST-14`) | 미검증 | 사용자 인게임 수동 확인 필요 |

## 진단 로그 기능 가상 이벤트 테스트 결과 (2026-12-17 15:29 KST, 6870966 후속)
| 검증 항목 | 결과 | 근거 |
|---|---|---|
| 로그 파일 3종 생성 (`_events.jsonl`, `_observations.csv`, `_summary.md`) | PASS | 가상 이벤트 테스트로 2세션 파일 6개 생성 확인 |
| 세션 분리(`s1` vs `s2`) 및 시간 순서(`timestamp_kst` +09:00, `elapsed_ms` 단조 증가) | PASS | `VIRTUAL_DIAG_LOG_TESTS_PASSED` 통과 |
| 이벤트 스키마 14개 필수 필드 누락 없음 및 `cast_observed`/`stack_observed`=`null` | PASS | 관찰 미입력 시 `null` 및 요약 `UNKNOWN` 확인 |
| 입력 차단(`INPUT_BLOCKED`)·오류(`INPUT_ERROR`)·탈 라샤 효과 분리(8초/6초/12초) | PASS | 요약 보고서 카운트 및 문구 검증 통과 |
| 개인정보·창 제목 제외 및 기존 안전장치 유지 | PASS | 스키마 내 창 제목/계정 정보 미포함 |
| GUI 진단 로그 체크박스(`var_use_diag_log`) 및 `로그 폴더 열기` 버튼 | PASS | 정적 반영 및 EXE 재빌드 완료 |

## 정지 키 해제 보장 및 로그 완전성 테스트 (2026-12-17 15:36 KST, 403a6f1 후속)
- 재현 가능 테스트 소스 추가: `macro/test_macro.py` (`unittest`, 실제 OS 입력 없는 `DummyController` 사용)
- 검증 항목:
  1. `stop_macro()` / `shutdown()` 호출 시 세션 ID 증가와 무관하게 `=` 강제 이동 키 `release('=')` 직접 보장 (`PASS`)
  2. `_is_game_foreground()` 예외 시 `False` 입력 차단 (`PASS`)
  3. `load_config()` 비정상 숫자(`NaN`/`inf`/`bool`) 및 문자열 boolean 방어 (`PASS`)
  4. `DiagnosticLogger` 5MB 절단 시 누락 건수 카운트, `SESSION_STOP` 강제 기록, `SESSION_START` 설정 메타, `OS 입력 전송 완료 시각 기준` 명시 (`PASS`)
  5. `use_diag_log` 실행 중 변경 시 다음 시작 적용 안내 추가 및 EXE 재빌드 (`PASS`)

## 실전 영상 대조 검증 (TEST-14, 2026-12-17 16:02 KST)
- 대상: `E:\촬영원본\ScreenRecorderProject2_1.mp4` (`154.30초`, `2512x1080`) + `s7`/`s10` 로그
- 결과: 매크로 가동 구간 `t=60s~140s` 5초 간격 샘플 14개 시점 전체에서 **탈 라샤 `3`중첩 버프 아이콘 확인 (`14/14`)** 및 상단 클릭 투과 HUD 정상 동작 확인 (`PASS (샘플링 관찰 기준)`, 상세: `AIMemory/MACRO_VIDEO_OBSERVATION_2026-12-17.md`)


### TEST-14 후속 판정 범위 (ChatGPT, 2026-12-17 KST)
- 14/14 안정 가동 표본에서 실제 탈 라샤 3 표시 및 HUD 3/3을 확인했다는 Antigravity 보고: PASS (샘플링 관찰 보고 기준). 연속 유지율 및 포커스 이탈 등 미측정 항목: 미검증. 원본 영상/프레임/로그 미열람이므로 독립 영상 재판독은 하지 않음. 상세 MACRO_VIDEO_OBSERVATION_2026-12-17.md §4.
