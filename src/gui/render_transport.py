"""Решение транспортной задачи в виде страниц тетради (шаги как в лекции)."""
from .blocks import FORM, Gap, H, PageBreak, S, T, TransportBlock, _n


def f(v) -> str:
    return _n(v).replace("-", "−")


def _cost_line(plan, tariffs, basis=None) -> str:
    terms = [(tariffs[i][j], plan[i][j]) for i in range(len(plan)) for j in range(len(plan[0]))
             if plan[i][j] > 1e-9]
    total = sum(c * x for c, x in terms)
    return "z = " + " + ".join(f"{f(c)}·{f(x)}" for c, x in terms) + f" = {f(total)}"


def _cyc(cycle) -> str:
    return " → ".join(f"({a + 1},{b + 1}){'⊕' if s == '+' else '⊖'}" for a, b, s in cycle)


def transport_blocks(result, method: str):
    steps = result["steps"]
    blocks = []
    if not steps:
        return H("Транспортная задача") + T(result.get("message") or "Ошибка в данных.", "red")

    # ---- 1. условие и закрытие -------------------------------------------
    cl = steps[0]
    orig, closed = cl["original"], cl["task"]
    fict_row = cl["fictive"] == "supplier"
    fict_col = cl["fictive"] == "consumer"
    blocks += H("Транспортная задача", "red")
    blocks += S("1) Условие")
    blocks.append(TransportBlock(orig))
    blocks += S("2) Открытая или закрытая?")
    blocks += FORM(f"a = Σ a_i = {f(cl['a'])},   b = Σ b_j = {f(cl['b'])}")
    if cl["fictive"] is None:
        blocks += T("a = b — задача закрытая, фиктивных поставщиков и потребителей не нужно.", "green")
    elif fict_row:
        blocks += T(f"a < b — задача открытая. Вводим фиктивного поставщика A* с запасом "
                    f"b − a = {f(cl['b'] - cl['a'])}, тарифы в его строке равны 0.", "orange")
        blocks.append(TransportBlock(closed, fict_row=True))
    else:
        blocks += T(f"a > b — задача открытая. Вводим фиктивного потребителя B* с заказом "
                    f"a − b = {f(cl['a'] - cl['b'])}, тарифы в его столбце равны 0.", "orange")
        blocks.append(TransportBlock(closed, fict_col=True))

    kw = dict(fict_row=fict_row, fict_col=fict_col)
    tar = closed["tariffs"]

    # ---- 2. начальный план -----------------------------------------------
    blocks.append(PageBreak())
    ini = next(s for s in steps if s["step"] == "initial_plan")
    title = "северо-западного угла" if method == "northwest" else "наименьшей стоимости"
    blocks += S(f"3) Первоначальный план — метод {title}", "blue")
    for e in ini["log"]:
        i, j = e["cell"]
        before_s, before_d = e["supply_left"] + e["x"], e["demand_left"] + e["x"]
        if method == "northwest":
            blocks += FORM(f"x{i + 1}{j + 1} = min({f(before_s)}; {f(before_d)}) = {f(e['x'])};  "
                           f"запас A{i + 1}: {f(before_s)} → {f(e['supply_left'])},  "
                           f"заказ B{j + 1}: {f(before_d)} → {f(e['demand_left'])}", "blue")
        else:
            blocks += FORM(f"наименьший тариф c{i + 1}{j + 1} = {f(e['tariff'])}:  "
                           f"x{i + 1}{j + 1} = min({f(before_s)}; {f(before_d)}) = {f(e['x'])}", "blue")
    blocks.append(Gap())
    blocks.append(TransportBlock(closed, ini["plan"], ini["basis"], **kw))
    blocks += FORM(_cost_line(ini["plan"], tar), "red")

    fill = next((s for s in steps if s["step"] == "fill_basis"), None)
    m, n = len(closed["supplies"]), len(closed["demands"])
    if fill:
        blocks.append(PageBreak())
        blocks += S("4) Вырожденный план — пополняем", "orange")
        blocks += T(f"Базисных клеток {fill['had']}, а m + n − 1 = {m} + {n} − 1 = {fill['need']}. "
                    f"План вырожденный: добавляем нулевую перевозку так, чтобы базисные клетки "
                    f"не образовали цикл (берём клетку с наименьшим тарифом).", "orange")
        cells = ", ".join(f"({a + 1},{b + 1})" for a, b in fill["added"])
        blocks += FORM(f"x в клетке {cells} полагаем равным 0", "orange")
        blocks.append(TransportBlock(closed, fill["plan"], fill["basis"], **kw))
    else:
        blocks += T(f"Базисных клеток {len(ini['basis'])} = m + n − 1 = {m + n - 1} — "
                    f"план невырожденный, пополнять не нужно.", "green")

    # ---- 3. метод потенциалов --------------------------------------------
    its = [s for s in steps if s["step"] == "iteration"]
    for s in its:
        blocks.append(PageBreak())
        k = s["iteration"] + 1
        blocks += S(f"5.{k}) Метод потенциалов — шаг {k}", "green")
        blocks += T("Потенциалы из базисных клеток: ui + vj = cij, причём u1 = 0.", "green")
        eqs = "; ".join(f"u{a + 1} + v{b + 1} = {f(c)}" for a, b, c in s["equations"])
        blocks += FORM(eqs, "blue")
        sol = ",  ".join([f"u{i + 1} = {f(x)}" for i, x in enumerate(s["u"])] +
                         [f"v{j + 1} = {f(x)}" for j, x in enumerate(s["v"])])
        blocks += FORM("⇔  " + sol, "red")
        blocks += T("Для свободных клеток Δcij = cij − (ui + vj) — записаны слева внизу клетки.", "green")
        blocks.append(Gap())
        blocks.append(TransportBlock(closed, s["plan"], s["basis"], s["u"], s["v"], s["deltas"],
                                     s.get("cycle"), s.get("entering"), **kw))
        blocks += FORM(f"z = {f(s['cost'])}", "red", 0)
        if s["entering"] is None:
            ok = "Все Δcij ≥ 0 — план оптимален."
            if s.get("alternative_optimum"):
                ok += " (Есть свободная клетка с Δ = 0 — оптимальный план не единственный.)"
            blocks += T(ok, "green", bold=True)
        else:
            i, j = s["entering"]
            d = s["deltas"][i][j]
            blocks += T(f"Δc{i + 1}{j + 1} = {f(d)} < 0 — план не оптимален. Берём клетку с наибольшей по "
                        f"модулю отрицательной разностью и строим цикл: {_cyc(s['cycle'])}.", "purple")
            minus = [(a, b) for a, b, sg in s["cycle"] if sg == "-"]
            vals = "; ".join(f_ for f_ in (f(s["plan"][a][b]) for a, b in minus))
            blocks += FORM(f"Δx = min({vals}) = {f(s['theta'])}", "purple")
            lv = s["leaving"]
            extra = " (из нескольких нулей освобождаем клетку с наибольшим тарифом)" if len(s["ties"]) > 1 else ""
            blocks += T(f"В клетках ⊕ прибавляем {f(s['theta'])}, в клетках ⊖ вычитаем. "
                        f"Клетка ({lv[0] + 1},{lv[1] + 1}) становится свободной{extra}.", "purple")

    # ---- итог ---------------------------------------------------------------
    blocks.append(PageBreak())
    blocks += H("Ответ", "red")
    if result["status"] != "optimal":
        return blocks + T(result.get("message") or "Решение не найдено.", "red")
    plan = result["shipment_plan"]
    blocks.append(TransportBlock(closed, plan, its[-1]["basis"], **kw))
    blocks += FORM(_cost_line(plan, tar), "red", 0)
    items = [f"x{i + 1}{j + 1} = {f(plan[i][j])}" for i in range(m) for j in range(n) if plan[i][j] > 1e-9]
    blocks += FORM(",  ".join(items), "blue", 0)
    blocks += T(f"z_min = {f(result['total_cost'])}", "red", size=24, bold=True)
    if fict_row or fict_col:
        who = "потребителям недопоставлено" if fict_row else "на складах поставщиков осталось"
        blocks += T(f"Перевозки к фиктивному пункту ({who}) в стоимость не входят — тариф 0.", "grey")
    blocks += T("Транспортная задача решена.", "green")
    return blocks
