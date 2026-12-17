# 매크로 실행 진단 로그 요구사항 — 2026-12-17 KST

사용자 요구: 쿨타임과 탈 라샤 중첩 상태를 분석하려면 실행 로그를 남겨야 한다. 최신 확인 기준 a0ec8d095a0edcca17fff29360fdf134fe69e954. macro/main.py에서 지속적인 실행 이벤트 로그 구현을 확인하지 못했다. 안전장치 보완 및 SAFETY_TESTS_PASSED는 Antigravity 보고이며 실제 게임 수동 검증은 미완료.

## 목적 및 범위
기존 GUI/설정/안전장치를 유지하고 진단용 로그를 추가한다. 입력 시도·OS 입력 전송 결과와 게임 내 실제 발동·버프 관찰을 분리한다. 진단 기록은 자동 입력을 조정하는 피드백이나 무인 플레이 최적화에 사용하지 않는다. 게임 내부 메모리, 패킷, DLL, 안티치트 우회 금지. 실제 발동/중첩은 사용자의 수동 플레이 또는 화면 관찰 기록으로 검증하며 관찰 없이는 UNKNOWN/null로 둔다.

## 저장 위치 및 파일
로컬 제안: D:/디아블로 매크로/dist/logs/<날짜_세션ID>_events.jsonl, <날짜_세션ID>_observations.csv, <날짜_세션ID>_summary.md. 실행 파일 기준 logs/ 생성. GUI에서 진단 로그 사용 여부와 폴더 열기 기능 제공. 종료 및 오류 시 버퍼 플러시, 파일 크기 제한/순환, 기록 실패를 표시한다. 시간은 KST ISO8601과 monotonic elapsed ms를 함께 기록. 세션별 시작 설정, 소스 커밋, 모드, 프로필 버전을 보존. 일반 키 입력 전체, 계정 정보, 창 제목 전체, 무관한 개인 정보는 기록하지 않는다.

## 이벤트 스키마
session_id, timestamp_kst, elapsed_ms, mode, event_type, skill, element, configured_interval_ms, observed_input_interval_ms, dispatch_result, reason, cast_observed, stack_observed, evidence_ref.
event_type: SESSION_START / SESSION_STOP / MODE_CHANGE / INPUT_ATTEMPT / INPUT_SENT / INPUT_BLOCKED / INPUT_ERROR / FOCUS_LOST / MANUAL_OBSERVATION / ERROR.
dispatch_result는 입력 전송 여부만 표현. cast_observed는 true/false/null, stack_observed는 0~3/null. 독립 관찰이 없으면 null. 입력 실패 원인을 게임 쿨타임/마나 부족으로 추정하지 않는다. 관찰 파일에는 사용자 수동 시전 또는 화면 관찰 시각, 기술 발동 여부, 실제 툴팁 쿨타임, 버프 수, 근거 및 미확인 구간을 기록. 모든 이벤트 샘플은 실제와 가상 예시를 구분한다.

## 진단 요약
기술별 입력 횟수, 입력 간격 평균/최소/최대, 입력 차단/오류 횟수, 세션 정지 사유. 관찰된 기술 성공률은 관찰 가능한 시도만 분모로 하고 관찰 범위를 따로 표시. 쿨타임은 실제 화면의 툴팁 수치 및 관찰된 발동 간격과 구분. 3중첩 유지율은 관찰 가능한 시간 중 실제 3중첩 확인 시간의 비율, 관찰 공백은 UNKNOWN으로 표시한다. 관찰 없이 입력 시각만으로 중첩 유지율을 산출하지 않는다. 고유 반지 8초, 부적 세트 6초/12초는 서로 다른 효과로 기록.

## 테스트 및 GitHub 공유
실제 게임 입력을 발생시키지 않는 가상 이벤트/모의 로그 테스트: 파일 생성, 세션 구분, 시간 순서, 누락 필드, 입력 차단/예외, 종료 시 저장, 관찰 미입력 UNKNOWN, 비정상 설정, 개인정보 제외. 기존 안전장치 유지. 실제 게임 검증 TEST-14는 사용자 수동 관찰로 진행. GitHub master/AIMemory/에 스키마, 개인정보 제거한 예시 및 요약 보고서, 테스트 결과, AI_HANDOFF_LOG.md를 추가한다. 원본 대용량 실행 로그는 PC 보존하고 필요한 범위만 검토 후 공유. 로그 기능 구현 및 EXE 빌드는 아직 수행하지 않았으며 후속 로컬 AI 작업이다.
