# 클릭 투과 6색 판정 오버레이 위젯
from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from src.models.item import COLOR_META, JudgmentResult


class ClickThroughOverlay(QWidget):
    """게임 화면 위에 마우스 클릭을 방해하지 않고 6색 판정을 표시한다."""

    def __init__(self, opacity: float = 0.92) -> None:
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowOpacity(opacity)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)

        self.badge_label = QLabel("대기 중")
        self.badge_label.setFont(QFont("Malgun Gothic", 11, QFont.Weight.Bold))
        self.reason_label = QLabel("")
        self.reason_label.setFont(QFont("Malgun Gothic", 9))
        self.reason_label.setWordWrap(True)

        layout.addWidget(self.badge_label)
        layout.addWidget(self.reason_label)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

        self.setFixedWidth(290)
        self.hide()

    def show_judgment(self, result: JudgmentResult, x: int, y: int) -> None:
        meta = COLOR_META[result.color]
        hex_color = meta["hex"]
        label = meta["label"]

        self.setStyleSheet(
            f"""
            QWidget {{
                background-color: rgba(15, 17, 23, 235);
                border: 2px solid {hex_color};
                border-radius: 8px;
            }}
            QLabel {{
                border: none;
                background: transparent;
                color: #F1F5F9;
            }}
            """
        )
        cache_tag = " [캐시]" if result.cached else ""
        self.badge_label.setText(f"● {label}{cache_tag}")
        self.badge_label.setStyleSheet(f"color: {hex_color}; border: none; background: transparent;")
        self.reason_label.setText(result.reason)

        self.adjustSize()
        # 툴팁을 가리지 않도록 주 모니터 우측 상단 고정 HUD 위치에 표시
        screen = QApplication.primaryScreen()
        if screen is not None:
            geom = screen.availableGeometry()
            hud_x = geom.right() - self.width() - 24
            hud_y = geom.top() + 24
            self.move(hud_x, hud_y)
        else:
            self.move(24, 24)
        self.show()
        self._hide_timer.start(3500)
