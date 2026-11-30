from __future__ import annotations

from src.core.problem import LinearTask, SolveResult
from src.methods.mimohod.primal_simplex import _normalize_task, _prepare_table, _solve_table, _pivot, EPS


def solve_artificial_basis(task: LinearTask) -> SolveResult:
    """Метод искусственного базиса (двухфазный).

    Фаза 1: F = -Σw -> max. Если max F < 0, система несовместна.
    Фаза 2: искусственные столбцы запрещены, решаем исходную f.
    """
    original = task
    task = _normalize_task(task)
    n = len(task["objective_coefficients"])
    n_art = sum(1 for s in task["constraint_signs"] if s in (">=", "="))

    table = _prepare_table(task, use_artificial=True)
    total = table["total_cols"]
    art = set(range(total - n_art, total))

    aux_c = [0.0] * total
    for j in art:
        aux_c[j] = -1.0
    phase1 = _solve_table(task, aux_c, table=table)
    for st in phase1["steps"]:
        st["phase"] = 1
    table = phase1["table"]

    residual = sum(table["b"][i] for i, col in enumerate(table["basis"]) if col in art)
    if phase1["status"] != "optimal" or residual > 1e-7:
        return {"status": "infeasible", "plan": None, "objective_value": None,
                "steps": phase1["steps"],
                "message": "Исходная система несовместна: искусственные переменные не обнуляются."}

    # выводим оставшиеся (нулевые) искусственные переменные из базиса
    for i, col in enumerate(list(table["basis"])):
        if col in art:
            j = next((j for j in range(total) if j not in art and abs(table["A"][i][j]) > EPS), None)
            if j is not None:
                _pivot(table, i, j)

    phase2 = _solve_table(task, task["objective_coefficients"], table=table, forbidden=art)
    for st in phase2["steps"]:
        st["phase"] = 2
    steps = phase1["steps"] + phase2["steps"]

    if phase2["status"] != "optimal":
        return {"status": phase2["status"], "plan": None, "objective_value": None, "steps": steps,
                "message": "Целевая функция не ограничена." if phase2["status"] == "unbounded"
                else "Превышен лимит итераций."}

    table = phase2["table"]
    plan = [0.0] * n
    for r, col in enumerate(table["basis"]):
        if col < n:
            plan[col] = table["b"][r]
    value = sum(original["objective_coefficients"][j] * plan[j] for j in range(n))
    return {"status": "optimal", "plan": plan, "objective_value": value, "steps": steps, "message": None}
