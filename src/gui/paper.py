"""Лист в клетку и виджет-«тетрадь» с перелистыванием."""
from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from .blocks import Block, draw_rich, paginate
from .theme import DESK, G, GRID, MARGIN, MARGIN_COL, PAGE_COLS, PAGE_ROWS, PAPER, hand


def paint_sheet(p: QPainter, w: float, h: float, margins: bool = True) -> None:
    p.fillRect(QRectF(0, 0, w, h), PAPER)
    p.setPen(QPen(GRID, 1))
    x = 0.0
    while x <= w:
        p.drawLine(QPointF(x, 0), QPointF(x, h))
        x += G
    y = 0.0
    while y <= h:
        p.drawLine(QPointF(0, y), QPointF(w, y))
        y += G
    if margins:
        p.setPen(QPen(MARGIN, 2))
        p.drawLine(QPointF(MARGIN_COL * G, 0), QPointF(MARGIN_COL * G, h))
        p.drawLine(QPointF(w - G, 0), QPointF(w - G, h))


class PaperPanel(QWidget):
    """Фон-листок для форм ввода (клетка в натуральную величину)."""

    def paintEvent(self, _):
        p = QPainter(self)
        paint_sheet(p, self.width(), self.height(), margins=False)


class PageView(QWidget):
    pageChanged = Signal(int, int)

    def __init__(self):
        super().__init__()
        self.pages: list[list[tuple[int, Block]]] = [[]]
        self.index = 0
        self._anim = QVariantAnimation(self, duration=280)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(lambda _: self.update())
        self._anim.finished.connect(self._done)
        self._old: QPixmap | None = None
        self._new: QPixmap | None = None
        self._dir = 1
        self.setFocusPolicy(Qt.StrongFocus)

    # --- данные -----------------------------------------------------------
    def set_blocks(self, blocks: list[Block]) -> None:
        self.pages = paginate(blocks)
        self.index = 0
        self._old = self._new = None
        self.pageChanged.emit(0, len(self.pages))
        self.update()

    def count(self) -> int:
        return len(self.pages)

    def go(self, i: int) -> None:
        i = max(0, min(len(self.pages) - 1, i))
        if i == self.index:
            return
        self._dir = 1 if i > self.index else -1
        self._old = self._pixmap(self.index)
        self._new = self._pixmap(i)
        self.index = i
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()
        self.pageChanged.emit(i, len(self.pages))

    def _done(self):
        self._old = self._new = None
        self.update()

    # --- рисование --------------------------------------------------------
    def _scale(self):
        W, Hh = PAGE_COLS * G, PAGE_ROWS * G
        s = min((self.width() - 24) / W, (self.height() - 24) / Hh)
        return s, (self.width() - W * s) / 2, (self.height() - Hh * s) / 2

    def _draw_page(self, p: QPainter, i: int):
        W, Hh = PAGE_COLS * G, PAGE_ROWS * G
        paint_sheet(p, W, Hh)
        x = (MARGIN_COL + 1) * G
        for row, block in self.pages[i]:
            block.paint(p, x, (1 + row) * G)
        draw_rich(p, (PAGE_COLS - 4) * G, (PAGE_ROWS - 1) * G - 6, f"— {i + 1} —", hand(18), "grey")

    def _pixmap(self, i: int) -> QPixmap:
        dpr = self.devicePixelRatioF()
        pm = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(DESK)
        p = QPainter(pm)
        self._draw_sheet_on(p, i)
        p.end()
        return pm

    def _draw_sheet_on(self, p: QPainter, i: int):
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        s, ox, oy = self._scale()
        W, Hh = PAGE_COLS * G * s, PAGE_ROWS * G * s
        p.fillRect(QRectF(ox + 5, oy + 6, W, Hh), QColor(0, 0, 0, 55))   # тень
        p.save()
        p.translate(ox, oy)
        p.scale(s, s)
        p.setClipRect(QRectF(0, 0, PAGE_COLS * G, PAGE_ROWS * G))
        self._draw_page(p, i)
        p.restore()

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), DESK)
        if self._anim.state() == QVariantAnimation.Running and self._old and self._new:
            t = self._anim.currentValue()
            w = self.width()
            p.drawPixmap(QPointF(-self._dir * w * t, 0), self._old)
            p.drawPixmap(QPointF(self._dir * w * (1 - t), 0), self._new)
        else:
            self._draw_sheet_on(p, self.index)

    # --- управление -------------------------------------------------------
    def wheelEvent(self, e):
        self.go(self.index + (1 if e.angleDelta().y() < 0 else -1))

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Right, Qt.Key_PageDown, Qt.Key_Space):
            self.go(self.index + 1)
        elif e.key() in (Qt.Key_Left, Qt.Key_PageUp):
            self.go(self.index - 1)
        elif e.key() == Qt.Key_Home:
            self.go(0)
        elif e.key() == Qt.Key_End:
            self.go(len(self.pages) - 1)

    def mousePressEvent(self, e):
        self.setFocus()
        x = e.position().x()
        if x > self.width() * 0.72:
            self.go(self.index + 1)
        elif x < self.width() * 0.28:
            self.go(self.index - 1)

    def render_png(self, i: int, path: str) -> None:
        self._pixmap(i).save(path)