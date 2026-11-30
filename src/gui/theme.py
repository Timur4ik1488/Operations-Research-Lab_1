"""Цвета, шрифт и размеры «тетради»."""
from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase

G = 26            # сторона клетки, px
PAGE_COLS = 36    # клеток по ширине листа
PAGE_ROWS = 30    # клеток по высоте листа
MARGIN_COL = 3    # красное поле слева

PAPER = QColor("#fdfcf5")
GRID = QColor("#c3d8ee")
MARGIN = QColor("#e57f8a")
DESK = QColor("#cdb892")

INK = {
    "blue": QColor("#1c3faa"), "red": QColor("#d11f2f"), "green": QColor("#0c8a4b"),
    "orange": QColor("#e07b00"), "purple": QColor("#7a2fb0"), "pink": QColor("#d6336c"),
    "black": QColor("#26262b"), "grey": QColor("#8a8f9a"),
}

# Рукописные шрифты с кириллицей: положите .ttf в src/gui/fonts (например Marck Script)
_PREFERRED = ["Marck Script", "Caveat", "Segoe Script", "Segoe Print", "Ink Free", "Bradley Hand",
              "Comic Sans MS", "Comic Neue", "Chalkboard SE"]
_family: str | None = None


def load_fonts() -> str:
    global _family
    for f in (Path(__file__).parent / "fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(f))
    have = set(QFontDatabase.families())
    _family = next((f for f in _PREFERRED if f in have), QFont().family())
    return _family


def color(c) -> QColor:
    return c if isinstance(c, QColor) else INK.get(c, QColor(c))


def hand(px: int = 20, bold: bool = False) -> QFont:
    f = QFont(_family or QFont().family())
    f.setPixelSize(px)
    f.setBold(bold)
    return f
