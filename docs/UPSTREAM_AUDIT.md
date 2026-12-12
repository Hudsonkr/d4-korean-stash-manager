# Upstream Repository Audit (`docs/UPSTREAM_AUDIT.md`)

작성일: 2026-12-13  
대상 프로젝트: `D4 Korean Stash Manager` (`D:\디아블로4_창고관리자`)

---

## 1. 참고 저장소 요약

| 저장소 | 커밋 해시 | 라이선스 | 언어/스택 | 핵심 참고 영역 |
|---|---|---|---|---|
| **Diablo4Companion** (`josdemmers/Diablo4Companion`) | `4a997e1ca7fbe73291375b8a0bb17d280c8faf1a` (2026-12-12) | MIT | C# (.NET / WPF) | 툴팁 영역 감지, InfinityBuilds 파싱 구조, Affix/Aspect/Unique/Rune 데이터 모델, 클릭 투과 오버레이 |
| **D4LF** (`d4lfteam/d4lf`) | `92ac1e9335ebc03f59aa9a07a8156f48ba7dccbd` (2026-12-06) | MIT | Python (PyQt6 / OpenCV / mss / rapidfuzz) | 화면 캡처(`mss`), 아이템 툴팁 크롭/인식(`perception`), 프로필 기반 필터링(`item`/`loot`), PyQt6 오버레이(`overlay`), PyInstaller 빌드(`build.py`) |
| **d4helper** (`kaljake70/d4helper`) | `58e04556438f0429cac36e900b7fb30291347f98` (2026-11-19) | (웹/문서 저장소) | HTML/JS/Markdown/이미지 | 한국어 디아블로4 용어, 시즌별 전리품 필터 개념, 오버레이 UI 배치 및 다크 테마 UX |

---

## 2. 재사용 및 참고 모듈 분석

### 2.1 Diablo4Companion
- **구조**: `D4Companion.Entities`, `D4Companion.Services`, `D4Companion.Constants`, `D4Companion.Helpers`
- **재사용/참고 대상**:
  - `InfinityBuildsBuild.cs` / `BuildsManagerInfinityBuilds.cs`: InfinityBuilds.gg 빌드 데이터 구조 참고.
  - `ItemTooltipDescriptor.cs`, `ItemAffixDescriptor.cs`, `ItemAspectDescriptor.cs`: 툴팁 내 등급(선조/고유/신화/전설), 위상, 속성(Affix), 위력(Item Power) 분리 모델.
  - `OverlayHandler.cs`: 게임 창 위에 클릭 투과(WS_EX_TRANSPARENT) 오버레이를 띄우는 방식.
- **제외 대상**: C#/.NET 종속 코드, Tesseract 영문 전용 설정, 자동 업데이트 업데이터.

### 2.2 D4LF
- **구조**: `src/perception`, `src/item`, `src/loot`, `src/overlay`, `src/profiles`, `src/desktop`
- **재사용/참고 대상**:
  - `mss` + `opencv-python` 기반 빠른 화면 캡처 및 마우스 주변 툴팁 ROI 크롭 파이프라인.
  - `rapidfuzz` 기반 OCR 오인식 보정(Fuzzy Matching) 패턴.
  - `PyQt6` 기반 투명/클릭 투과 오버레이 창 구현 패턴.
  - `build.py`의 PyInstaller 단일 실행 파일(`--onefile`, `--noconsole`) 패키징 전략.
- **제외 대상**: `saapi64.dll` (메모리/DLL 접근 금지 원칙에 따라 완전 배제), `pynput` 기반 자동 클릭/입력 자동화(게임 입력 자동화 금지 원칙에 따라 배제).

### 2.3 d4helper
- **참고 대상**:
  - `전리품필터/`, `시즌15/`, `images/overlay_*.png`: 한국어 유저에게 직관적인 색상 구분, 다크 테마 HUD 배치, 간략한 판정 사유 표기 방식.

---

## 3. 보안 및 정책 준수 확인
- **금지 사항 준수**: 유료 API, 클라우드 전송, 게임 입력 자동화(매크로/키·마우스 전송), 메모리 읽기, DLL 삽입(`saapi64.dll` 등) 일체 사용하지 않음.
- **안전 판정 원칙**: OCR 신뢰도 미달, 텍스트 누락, 미확인 속성 시 절대 `폐품후보(빨간색)`로 분류하지 않고 `확인필요(노란색)`로 격리함.
