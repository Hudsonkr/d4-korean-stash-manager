# 다크 테마 메인 컨트롤 윈도우
from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QInputDialog,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from src.models.item import COLOR_META, JudgmentColor, JudgmentResult


DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0F1117;
    color: #E2E8F0;
    font-family: 'Malgun Gothic', 'Segoe UI', sans-serif;
}
QFrame#card {
    background-color: #1A1D27;
    border: 1px solid #2A2F3D;
    border-radius: 8px;
}
QPushButton {
    background-color: #2563EB;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: #1D4ED8;
}
QPushButton#secondary {
    background-color: #2A2F3D;
    color: #E2E8F0;
}
QPushButton#secondary:hover {
    background-color: #374151;
}
QTextEdit {
    background-color: #0B0D12;
    color: #CBD5E1;
    border: 1px solid #2A2F3D;
    border-radius: 6px;
    font-family: 'Consolas', 'Malgun Gothic', monospace;
    font-size: 12px;
}
"""


class MainWindow(QMainWindow):
    """디아블로4 한글 창고 관리자 메인 UI."""

    toggle_monitoring = pyqtSignal(bool)
    clear_cache_requested = pyqtSignal()
    reload_profile_requested = pyqtSignal()
    update_profile_url_requested = pyqtSignal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("D4 한글 창고 관리자 · 메쿠나 정전기장 눈보라 (S16)")
        self.resize(520, 640)
        self.setStyleSheet(DARK_STYLESHEET)
        self._running = False

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        # 상단 상태 카드
        header_card = QFrame()
        header_card.setObjectName("card")
        h_layout = QVBoxLayout(header_card)
        title = QLabel("디아블로4 한글 창고 관리자 (D4 Korean Stash Manager)")
        title.setFont(QFont("Malgun Gothic", 12, QFont.Weight.Bold))
        self.status_label = QLabel("상태: 대기 중 · 빌드: 시즌16 원소술사 (메쿠나 정전기장 눈보라)")
        self.status_label.setStyleSheet("color: #94A3B8;")
        h_layout.addWidget(title)
        h_layout.addWidget(self.status_label)
        root.addWidget(header_card)

        # 제어 버튼
        btn_row = QHBoxLayout()
        self.btn_toggle = QPushButton("감시 시작")
        self.btn_toggle.clicked.connect(self._on_toggle)
        self.btn_clear = QPushButton("OCR 캐시 초기화")
        self.btn_clear.setObjectName("secondary")
        self.btn_clear.clicked.connect(self.clear_cache_requested.emit)
        self.btn_reload = QPushButton("프로필 새로고침")
        self.btn_reload.setObjectName("secondary")
        self.btn_reload.clicked.connect(self.reload_profile_requested.emit)
        self.btn_update = QPushButton("패치/빌드 업데이트")
        self.btn_update.setObjectName("secondary")
        self.btn_update.clicked.connect(self._on_update_url)
        btn_row.addWidget(self.btn_toggle)
        btn_row.addWidget(self.btn_clear)
        btn_row.addWidget(self.btn_reload)
        btn_row.addWidget(self.btn_update)
        root.addLayout(btn_row)

        # 6색 범례 카드
        legend_card = QFrame()
        legend_card.setObjectName("card")
        l_layout = QHBoxLayout(legend_card)
        for color in JudgmentColor:
            meta = COLOR_META[color]
            lbl = QLabel(f"● {meta['label']}")
            lbl.setStyleSheet(f"color: {meta['hex']}; font-weight: bold;")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            l_layout.addWidget(lbl)
        root.addWidget(legend_card)

        # 실시간 판정 로그
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setPlaceholderText("창고나 소지품에서 장비에 마우스를 올리면 자동 판정 결과가 여기에 기록됩니다.")
        root.addWidget(self.log_box, 1)

    def _on_toggle(self) -> None:
        self._running = not self._running
        if self._running:
            self.btn_toggle.setText("감시 일시정지")
            self.status_label.setText("상태: 감시 중 (마우스오버 툴팁 자동 감지)")
            self.status_label.setStyleSheet("color: #22C55E;")
        else:
            self.btn_toggle.setText("감시 시작")
            self.status_label.setText("상태: 일시정지")
            self.status_label.setStyleSheet("color: #EAB308;")
        self.toggle_monitoring.emit(self._running)

    def _on_update_url(self) -> None:
        url, ok = QInputDialog.getText(
            self,
            "빌드/패치 프로필 업데이트",
            "공개 YAML 프로필 URL을 입력하세요 (예: GitHub Raw URL):",
        )
        if ok and url.strip():
            self.update_profile_url_requested.emit(url.strip())

    def append_info(self, message: str) -> None:
        self.log_box.append(f"[안내] {message}")

    def append_result(self, result: JudgmentResult, elapsed_ms: float) -> None:
        meta = COLOR_META[result.color]
        name = result.tooltip.name if result.tooltip and result.tooltip.name else "미확인 아이템"
        cache_str = "캐시" if result.cached else f"{elapsed_ms:.0f}ms"
        self.log_box.append(f"[{meta['label']}] {name} — {result.reason} ({cache_str})")
