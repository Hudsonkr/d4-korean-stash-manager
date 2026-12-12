# EXE 빌드 및 실행 결과 (`docs/BUILD_REPORT.md`)

- **대상 경로**: `D:\디아블로4_창고관리자\dist\D4_Stash_Manager.exe`
- **포함 리소스**:
  - `models/korean_rec.onnx` + `models/korean_dict.txt` (오프라인 한국어 OCR)
  - `profiles/mekuna_shockuna_s16.yaml` (시즌16 메쿠나 정전기장 눈보라 빌드)
- **제외 모듈**: `torch`, `tensorflow`, `scipy`, `pandas`, `PySide6`, `numba` 등 미사용 거대 라이브러리 제외로 단일 EXE 압축 해제 오류(`gft.cp311-win_amd64.pyd`) 방지.
