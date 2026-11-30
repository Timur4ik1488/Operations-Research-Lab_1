"""Формы ввода: поля «пишутся» прямо на клетчатом листе (подчёркивание вместо рамок)."""
from fractions import Fraction

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox,
                               QVBoxLayout, QWidget)

from . import theme
from .paper import PaperPanel
from .theme import G


def parse_num(text: str) -> float:
    t = text.strip().replace(",", ".").replace("−", "-")
    if not t:
        raise ValueError("Есть пустое поле — заполните все клетки.")
    try:
        return float(Fraction(t))
    except (ValueError, ZeroDivisionError):
        raise ValueError(f"Не удалось прочитать число «{text}».")


def ink_qss(col="#1c3faa", size=21):
    fam = theme.hand().family()
    return (f"QLineEdit{{background:transparent;border:none;border-bottom:2px solid {col};"
            f"color:{col};font-family:'{fam}';font-size:{size}px;padding:0 2px;}}"
            f"QLineEdit:focus{{border-bottom:2px solid #d11f2f;}}")


def label(text, col="#26262b", size=21, bold=False) -> QLabel:
    lb = QLabel(text)
    lb.setStyleSheet(f"color:{col};font-family:'{theme.hand().family()}';font-size:{size}px;"
                     f"font-weight:{'bold' if bold else 'normal'};background:transparent;")
    return lb


def ink_edit(text="", width=62) -> QLineEdit:
    e = QLineEdit(text)
    e.setFixedSize(width, G + 6)
    e.setAlignment(Qt.AlignCenter)
    e.setStyleSheet(ink_qss())
    return e


def sticker(text, col="#1c3faa") -> QPushButton:
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setStyleSheet(f"QPushButton{{background:transparent;color:{col};border:2px solid {col};border-radius:7px;"
                    f"font-family:'{theme.hand().family()}';font-size:20px;padding:2px 12px;}}"
                    f"QPushButton:hover{{background:rgba(255,224,120,160);}}")
    return b


def spin(lo, hi, val) -> QSpinBox:
    s = QSpinBox()
    s.setRange(lo, hi)
    s.setValue(val)
    s.setFixedSize(64, G + 6)
    s.setAlignment(Qt.AlignCenter)
    fam = theme.hand().family()
    s.setStyleSheet(f"QSpinBox{{background:transparent;border:none;border-bottom:2px solid #1c3faa;"
                    f"color:#1c3faa;font-family:'{fam}';font-size:21px;}}"
                    f"QSpinBox:focus{{border-bottom:2px solid #d11f2f;}}"
                    f"QSpinBox::up-button,QSpinBox::down-button{{width:0px;height:0px;border:none;}}")
    return s


class Cycler(QPushButton):
    """Кнопка-знак: клик переключает значение по кругу (≤ → = → ≥)."""

    def __init__(self, options, shown, value, col="#d11f2f"):
        super().__init__()
        self.options, self.shown = options, shown
        self.idx = options.index(value)
        self.setFixedSize(46, G + 6)
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet(f"QPushButton{{background:transparent;border:none;color:{col};"
                           f"font-family:'{theme.hand().family()}';font-size:24px;font-weight:bold;}}"
                           f"QPushButton:hover{{background:rgba(255,224,120,160);border-radius:6px;}}")
        self.clicked.connect(self._next)
        self._upd()

    def _next(self):
        self.idx = (self.idx + 1) % len(self.options)
        self._upd()

    def _upd(self):
        self.setText(self.shown[self.idx])

    def value(self):
        return self.options[self.idx]


def _wrap_row(widgets) -> QHBoxLayout:
    h = QHBoxLayout()
    h.setSpacing(4)
    for w in widgets:
        h.addWidget(w)
    h.addStretch()
    return h


class BaseForm(PaperPanel):
    def __init__(self):
        super().__init__()
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(G * 2, G, G * 2, G)
        self.root.setSpacing(6)
        self.root.setAlignment(Qt.AlignTop)

    def clear(self, layout):
        while layout.count():
            it = layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
            elif it.layout():
                self.clear(it.layout())


class LPForm(BaseForm):
    """c, A, знаки, b, направление и знаки переменных (+ план x° для проверки оптимальности)."""

    def __init__(self, example: dict, with_plan=False, title="Введите задачу", ways=None):
        super().__init__()
        self.with_plan = with_plan
        self.example = example
        self.n, self.m = len(example["objective_coefficients"]), len(example["right_sides"])
        self.root.addWidget(label(title, "#d11f2f", 30, True))
        top = QHBoxLayout()
        self.sn, self.sm = spin(1, 8, self.n), spin(1, 8, self.m)
        self.goal = Cycler([True, False], ["max", "min"], example["maximize"], "#7a2fb0")
        self.goal.setFixedWidth(64)
        for w in (label("переменных:"), self.sn, label("   ограничений:"), self.sm, label("   цель:"), self.goal):
            top.addWidget(w)
        ex = sticker("пример", "#0c8a4b")
        ex.clicked.connect(self.load_example)
        top.addSpacing(18)
        top.addWidget(ex)
        top.addStretch()
        self.root.addLayout(top)
        self.way = None
        if ways:   # выбор способа решения: [(значение, подпись), ...]
            self.way = Cycler([w[0] for w in ways], [w[1] for w in ways], ways[0][0], "#7a2fb0")
            self.way.setFixedWidth(260)
            self.root.addLayout(_wrap_row([label("способ решения:"), self.way, label("(клик — сменить)", "#8a8f9a", 17)]))
        self.body = QVBoxLayout()
        self.body.setSpacing(4)
        self.root.addLayout(self.body)
        self.root.addStretch()
        self.sn.valueChanged.connect(self.rebuild)
        self.sm.valueChanged.connect(self.rebuild)
        self.goal.clicked.connect(self._sync_goal)
        self.state = None
        self.load_example()

    # --- состояние -------------------------------------------------------
    def load_example(self):
        e = self.example
        self.n, self.m = len(e["objective_coefficients"]), len(e["right_sides"])
        for s, v in ((self.sn, self.n), (self.sm, self.m)):
            s.blockSignals(True)
            s.setValue(v)
            s.blockSignals(False)
        self.goal.idx = self.goal.options.index(e["maximize"])
        self.goal._upd()
        self.state = {
            "c": [str(x) for x in e["objective_coefficients"]],
            "A": [[str(x) for x in r] for r in e["constraint_matrix"]],
            "b": [str(x) for x in e["right_sides"]], "signs": list(e["constraint_signs"]),
            "xs": list(e.get("constraint_signs_of_xi", [">="] * self.n)),
            "plan": [str(x) for x in e.get("plan", [""] * self.n)],
        }
        self._build()

    def rebuild(self):
        self._save()
        self.n, self.m = self.sn.value(), self.sm.value()
        self._build()

    def _save(self):
        if not hasattr(self, "ec"):
            return
        self.state = {
            "c": [e.text() for e in self.ec], "A": [[e.text() for e in r] for r in self.eA],
            "b": [e.text() for e in self.eb], "signs": [s.value() for s in self.es],
            "xs": [s.value() for s in self.ex], "plan": [e.text() for e in self.ep],
        }

    def _fit(self, lst, n, fill):
        return (list(lst) + [fill] * n)[:n]

    def _build(self):
        st, n, m = self.state, self.n, self.m
        self.clear(self.body)
        self.body.addWidget(label("Целевая функция:", "#7a2fb0", 22, True))
        self.ec = [ink_edit(v) for v in self._fit(st["c"], n, "")]
        row = [label("f(x) = ")]
        for j, e in enumerate(self.ec):
            row += [e, label(f"x{j + 1}" + (" +" if j < n - 1 else ""))]
        self.goal_lab = label(self.goal.text(), "#7a2fb0", 22, True)
        row += [label(" →"), self.goal_lab]
        self.body.addLayout(_wrap_row(row))
        self.body.addWidget(label("Ограничения:", "#7a2fb0", 22, True))
        self.eA, self.es, self.eb = [], [], []
        for i in range(m):
            rowv = self._fit(st["A"][i] if i < len(st["A"]) else [], n, "")
            es = [ink_edit(v) for v in rowv]
            sg = Cycler(["<=", "=", ">="], ["≤", "=", "≥"], self._fit(st["signs"], m, "<=")[i])
            eb = ink_edit(self._fit(st["b"], m, "")[i])
            row = []
            for j, e in enumerate(es):
                row += [e, label(f"x{j + 1}" + (" +" if j < n - 1 else ""))]
            row += [sg, eb]
            self.body.addLayout(_wrap_row(row))
            self.eA.append(es)
            self.es.append(sg)
            self.eb.append(eb)
        self.body.addWidget(label("Знаки переменных (клик — сменить):", "#7a2fb0", 22, True))
        self.ex = [Cycler([">=", "<=", "∀"], ["≥ 0", "≤ 0", "любой"], v, "#0c8a4b")
                   for v in self._fit(st["xs"], n, ">=")]
        row = []
        for j, c in enumerate(self.ex):
            c.setFixedWidth(78)
            row += [label(f"x{j + 1}"), c]
        self.body.addLayout(_wrap_row(row))
        self.ep = [ink_edit(v) for v in self._fit(st["plan"], n, "")]
        if self.with_plan:
            self.body.addWidget(label("Проверяемый план:", "#7a2fb0", 22, True))
            row = [label("x° = (")]
            for j, e in enumerate(self.ep):
                row += [e] + ([label(";")] if j < n - 1 else [])
            row += [label(")")]
            self.body.addLayout(_wrap_row(row))

    def _sync_goal(self):
        try:
            self.goal_lab.setText(self.goal.text())
        except (RuntimeError, AttributeError):
            pass

    # --- результат -------------------------------------------------------
    def get_task(self):
        self._save()
        s = self.state
        n, m = self.n, self.m
        return {
            "objective_coefficients": [parse_num(t) for t in s["c"][:n]],
            "constraint_matrix": [[parse_num(t) for t in s["A"][i][:n]] for i in range(m)],
            "constraint_signs": s["signs"][:m],
            "right_sides": [parse_num(t) for t in s["b"][:m]],
            "maximize": self.goal.value(),
            "constraint_signs_of_xi": s["xs"][:n],
        }

    def get_plan(self):
        self._save()
        return [parse_num(t) for t in self.state["plan"][: self.n]]

    def get_way(self):
        return self.way.value() if self.way else None


class TransportForm(BaseForm):
    def __init__(self, example: dict):
        super().__init__()
        self.example = example
        self.root.addWidget(label("Введите транспортную задачу", "#d11f2f", 30, True))
        top = QHBoxLayout()
        self.sm, self.sn = spin(1, 7, 3), spin(1, 7, 4)
        self.meth = Cycler(["min_cost", "northwest"], ["наим. стоимости", "сев.-зап. угол"], "min_cost", "#7a2fb0")
        self.meth.setFixedWidth(260)
        for w in (label("поставщиков:"), self.sm, label("   потребителей:"), self.sn, label("   способ (начальный план):"), self.meth):
            top.addWidget(w)
        ex = sticker("пример", "#0c8a4b")
        ex.clicked.connect(self.load_example)
        top.addSpacing(18)
        top.addWidget(ex)
        top.addStretch()
        self.root.addLayout(top)
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(8)
        self.grid.setVerticalSpacing(6)
        wrap = QHBoxLayout()
        wrap.addLayout(self.grid)
        wrap.addStretch()
        self.root.addLayout(wrap)
        self.root.addStretch()
        self.sm.valueChanged.connect(self.rebuild)
        self.sn.valueChanged.connect(self.rebuild)
        self.state = None
        self.load_example()

    def load_example(self):
        e = self.example
        self.state = {"c": [[str(x) for x in r] for r in e["tariffs"]], "a": [str(x) for x in e["supplies"]],
                      "b": [str(x) for x in e["demands"]]}
        for s, v in ((self.sm, len(e["supplies"])), (self.sn, len(e["demands"]))):
            s.blockSignals(True)
            s.setValue(v)
            s.blockSignals(False)
        self._build()

    def _save(self):
        if hasattr(self, "ec"):
            self.state = {"c": [[e.text() for e in r] for r in self.ec], "a": [e.text() for e in self.ea],
                          "b": [e.text() for e in self.eb]}

    def rebuild(self):
        self._save()
        self._build()

    def _build(self):
        self.clear(self.grid)
        m, n, st = self.sm.value(), self.sn.value(), self.state
        get = lambda lst, i: lst[i] if i < len(lst) else ""
        self.grid.addWidget(label("запасы a", "#d11f2f", 20, True), 0, 1)
        self.grid.addWidget(label("заказы b →", "#d11f2f", 20, True), 1, 0)
        self.eb = [ink_edit(get(st["b"], j)) for j in range(n)]
        for j, e in enumerate(self.eb):
            self.grid.addWidget(label(f"B{j + 1}", "#1c3faa", 21, True), 0, 2 + j, Qt.AlignHCenter)
            self.grid.addWidget(e, 1, 2 + j)
        self.ea, self.ec = [], []
        for i in range(m):
            self.grid.addWidget(label(f"A{i + 1}", "#1c3faa", 21, True), 2 + i, 0, Qt.AlignRight)
            ea = ink_edit(get(st["a"], i))
            self.ea.append(ea)
            self.grid.addWidget(ea, 2 + i, 1)
            row = [ink_edit(get(get(st["c"], i) if i < len(st["c"]) else [], j)) for j in range(n)]
            for j, e in enumerate(row):
                self.grid.addWidget(e, 2 + i, 2 + j)
            self.ec.append(row)
        self.grid.addWidget(label("клетки внутри — тарифы c_ij", "#8a8f9a", 17), 2 + m, 2, 1, max(n, 3))

    def get_task(self):
        self._save()
        s = self.state
        m, n = self.sm.value(), self.sn.value()
        return {"tariffs": [[parse_num(t) for t in r[:n]] for r in s["c"][:m]],
                "supplies": [parse_num(t) for t in s["a"][:m]],
                "demands": [parse_num(t) for t in s["b"][:n]]}

    def get_method(self):
        return self.meth.value()
