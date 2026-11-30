"""Окно приложения: полка с тетрадями -> выбранная тетрадь (ввод и листы решения)."""
import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QMainWindow, QPushButton, QStackedWidget,
                               QVBoxLayout, QWidget)

from . import theme
from .blocks import H, T, draw_centered, draw_rich, wrap
from .forms import label, sticker
from .paper import PageView
from .registry import make_methods
from .theme import DESK, hand


class Shelf(QWidget):
    """Стол с тетрадями: клик по обложке открывает тетрадь."""

    def __init__(self, methods, on_open):
        super().__init__()
        self.methods, self.on_open, self.hover = methods, on_open, -1
        self.setMouseTracking(True)

    def _rects(self):
        cols, rows = 3, 2
        w, h = self.width(), self.height() - 70
        cw, ch = min(250, w / cols - 30), min(330, h / rows - 30)
        gx, gy = (w - cols * cw) / (cols + 1), (h - rows * ch) / (rows + 1)
        return [QRectF(gx + (k % cols) * (cw + gx), 70 + gy + (k // cols) * (ch + gy), cw, ch)
                for k in range(len(self.methods))]

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        p.fillRect(self.rect(), DESK)
        p.setPen(QColor(0, 0, 0, 18))
        for y in range(0, self.height(), 9):
            p.drawLine(0, y, self.width(), y)
        draw_centered(p, self.width() / 2, 36, "Выберите тетрадь", hand(34, True), "#3a2b14")
        for k, (r, m) in enumerate(zip(self._rects(), self.methods)):
            if k == self.hover:
                r = r.translated(0, -8)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 60))
            p.drawRoundedRect(r.translated(6, 8), 10, 10)
            c = QColor(m["cover"])
            p.setBrush(c)
            p.drawRoundedRect(r, 10, 10)
            p.setBrush(c.darker(130))
            p.drawRoundedRect(QRectF(r.left(), r.top(), r.width() * 0.07, r.height()), 6, 6)
            p.setPen(QPen(QColor(255, 255, 255, 70), 3))
            p.drawLine(QPointF(r.left() + r.width() * 0.12, r.top() + 14), QPointF(r.right() - 14, r.top() + 14))
            # этикетка
            lab = QRectF(r.left() + r.width() * 0.13, r.top() + r.height() * 0.24, r.width() * 0.81, r.height() * 0.5)
            p.setPen(QPen(QColor("#222"), 2))
            p.setBrush(QColor("#fdfcf5"))
            p.drawRoundedRect(lab, 4, 4)
            draw_centered(p, lab.center().x(), lab.top() + 22, "ТЕТРАДЬ", hand(15), "grey")
            font = hand(22, True)
            lines = wrap(m["title"], font, lab.width() - 16)
            for i, ln in enumerate(lines):
                draw_centered(p, lab.center().x(), lab.top() + 58 + i * 28, ln, font, "#1c3faa")
            draw_centered(p, lab.center().x(), lab.bottom() - 16, m["sub"], hand(16), "#d11f2f")
            draw_centered(p, r.center().x() + r.width() * 0.04, r.bottom() - 26, "по линейному программированию",
                          hand(13), "white")

    def _hit(self, pos):
        for k, r in enumerate(self._rects()):
            if r.contains(pos):
                return k
        return -1

    def mouseMoveEvent(self, e):
        h = self._hit(e.position())
        if h != self.hover:
            self.hover = h
            self.setCursor(Qt.PointingHandCursor if h >= 0 else Qt.ArrowCursor)
            self.update()

    def mousePressEvent(self, e):
        k = self._hit(e.position())
        if k >= 0:
            self.on_open(k)


class Notebook(QWidget):
    """Одна тетрадь: первый лист — ввод, дальше листы решения."""

    def __init__(self, method, on_back):
        super().__init__()
        self.method = method
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        bar = QWidget()
        bar.setStyleSheet(f"background:{method['cover']};")
        h = QHBoxLayout(bar)
        h.setContentsMargins(12, 6, 12, 6)
        self.btn = lambda t: self._style(sticker(t, "white"))
        back, self.b_in, self.b_solve = self.btn("◀ на полку"), self.btn("✎ ввод"), self.btn("Решить ✔")
        prev, nxt = self.btn("◀"), self.btn("▶")
        self.counter = QLabel("")
        self.counter.setStyleSheet(f"color:white;font-family:'{theme.hand().family()}';font-size:20px;")
        for w in (back, self.b_in, self.b_solve):
            h.addWidget(w)
        h.addStretch()
        for w in (prev, self.counter, nxt):
            h.addWidget(w)
        v.addWidget(bar)
        self.stack = QStackedWidget()
        self.view = PageView()
        self.stack.addWidget(method["form"])
        self.stack.addWidget(self.view)
        v.addWidget(self.stack)
        back.clicked.connect(on_back)
        self.b_in.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.b_solve.clicked.connect(self.solve)
        prev.clicked.connect(lambda: self.view.go(self.view.index - 1))
        nxt.clicked.connect(lambda: self.view.go(self.view.index + 1))
        self.view.pageChanged.connect(lambda i, n: self.counter.setText(f"лист {i + 1} из {n}"))

    @staticmethod
    def _style(b):
        b.setStyleSheet(b.styleSheet().replace("rgba(255,224,120,160)", "rgba(255,255,255,70)"))
        return b

    def solve(self):
        try:
            blocks = self.method["run"]()
        except Exception as e:   # ввод/метод не смогли — показываем на листе, а не падаем
            blocks = H("Не получилось", "red") + T(f"{type(e).__name__}: {e}", "red")
        self.view.set_blocks(blocks)
        self.stack.setCurrentIndex(1)
        self.view.setFocus()


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Тетрадь по линейному программированию")
        self.resize(1240, 900)
        self.methods = make_methods()
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.shelf = Shelf(self.methods, self.open_notebook)
        self.stack.addWidget(self.shelf)
        self.books = {}

    def open_notebook(self, k):
        if k not in self.books:
            self.books[k] = Notebook(self.methods[k], self.close_notebook)
            self.stack.addWidget(self.books[k])
        self.stack.setCurrentWidget(self.books[k])

    def close_notebook(self):
        self.stack.setCurrentWidget(self.shelf)


def run():
    app = QApplication(sys.argv)
    theme.load_fonts()
    w = Window()
    w.show()
    sys.exit(app.exec())
