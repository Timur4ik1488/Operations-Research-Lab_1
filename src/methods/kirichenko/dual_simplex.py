from typing import Optional, Tuple
import copy

from src.core.problem import LinearTask, SolveResult


def build_simplex_table(task: LinearTask) -> Tuple[list[list[float]], list[int], list[str]]:
    """
    Строит начальную симплекс-таблицу двойственного симплекс-метода.
    Выполняет замену переменных для x_j <= 0 (x_j' = -x_j >= 0)
    и расщепление равенств '=' на два противоположных неравенства '<=' и '>='.
    """
    c = list(task['objective_coefficients'])
    A = [list(row) for row in task['constraint_matrix']]
    b = list(task['right_sides'])
    signs = list(task['constraint_signs'])
    xi_signs = list(task.get('constraint_signs_of_xi') or ['>='] * len(c))

    num_vars = len(c)

    # Замена переменных для x_j <= 0: x_j' = -x_j >= 0
    # При этом в столбце j матрицы A знаки меняются на противоположные,
    # а коэффициент целевой функции c[j] меняет знак.
    for j in range(num_vars):
        if xi_signs[j] == '<=':
            c[j] = -c[j]
            for i in range(len(A)):
                A[i][j] = -A[i][j]

    # Нормализация ограничений к виду sum(a_ij * x_j) <= b_i:
    # 1) '>=' умножается на -1 -> '<='
    # 2) '=' расщепляется на <= b_i и >= b_i (умноженное на -1 -> <= -b_i)
    norm_A = []
    norm_b = []

    for i in range(len(b)):
        sign = signs[i]
        row = list(A[i])
        rhs = b[i]

        if sign == '<=':
            norm_A.append(row)
            norm_b.append(rhs)
        elif sign == '>=':
            norm_A.append([-x for x in row])
            norm_b.append(-rhs)
        elif sign == '=':
            norm_A.append(row)
            norm_b.append(rhs)
            norm_A.append([-x for x in row])
            norm_b.append(-rhs)

    num_constraints = len(norm_b)
    num_cols = num_vars + num_constraints + 1
    num_rows = num_constraints + 1

    table = [[0.0 for _ in range(num_cols)] for _ in range(num_rows)]
    basics = []

    for i in range(num_constraints):
        for j in range(num_vars):
            table[i][j] = norm_A[i][j]

        # Добавляем балансовую переменную s_i
        slack_index = num_vars + i
        table[i][slack_index] = 1.0
        basics.append(slack_index)

        table[i][-1] = norm_b[i]

    # Индексная строка
    mult = 1 if task['maximize'] else -1
    for j in range(num_vars):
        table[-1][j] = -c[j] * mult

    return table, basics, xi_signs


def get_pivot_row(simplex: list[list[float]]) -> Optional[int]:
    """Выбор ведущей строки по наименьшему (наибольшему по модулю) отрицательному b_i."""
    min_b = -1e-9
    pivot_row = None

    num_constraints = len(simplex) - 1

    for i in range(num_constraints):
        b_i = simplex[i][-1]

        if b_i < min_b:
            min_b = b_i
            pivot_row = i

    return pivot_row


def get_pivot_column(simplex: list[list[float]], pivot_row: int) -> Optional[int]:
    """Выбор ведущего столбца по минимальному отношению delta_j / |a_rj| среди a_rj < 0."""
    min_ratio = float('inf')
    pivot_col = None

    rows_coefs = simplex[pivot_row]
    index_row = simplex[-1]

    num_cols = len(rows_coefs) - 1

    for i in range(num_cols):
        a_i = rows_coefs[i]

        if a_i < -1e-9:
            delta_j = max(0.0, index_row[i])
            ratio = delta_j / abs(a_i)

            if ratio < min_ratio:
                min_ratio = ratio
                pivot_col = i

    return pivot_col


def recalculate_table(simplex: list[list[float]], pivot_row: int, pivot_column: int) -> None:
    """Шаг исключения Гаусса-Жордана для всей симплекс-таблицы."""
    num_rows = len(simplex)
    num_cols = len(simplex[0])

    pivot_elem = simplex[pivot_row][pivot_column]
    old_pivot_row = list(simplex[pivot_row])

    for j in range(num_cols):
        simplex[pivot_row][j] = old_pivot_row[j] / pivot_elem

    for i in range(num_rows):
        if i == pivot_row:
            continue

        projection = simplex[i][pivot_column]

        for j in range(num_cols):
            simplex[i][j] = simplex[i][j] - projection * simplex[pivot_row][j]

            if abs(simplex[i][j]) < 1e-10:
                simplex[i][j] = 0.0


def solve_dual_simplex(task: LinearTask) -> SolveResult:
    """Решить задачу линейного программирования двойственным симплекс-методом."""
    xi_signs = list(task.get('constraint_signs_of_xi') or ['>='] * len(task['objective_coefficients']))
    if any(s == '∀' for s in xi_signs):
        return SolveResult(
            status="infeasible",
            plan=None,
            objective_value=None,
            steps=[],
            message="Двойственный симплекс-метод не поддерживает свободные переменные '∀' без изменения размерности задачи."
        )

    simplex_table, basis, xi_signs = build_simplex_table(task=task)
    steps = [{"tableau": copy.deepcopy(simplex_table), "basis": list(basis)}]

    # Проверка двойственной допустимости начального базиса
    if any(delta < -1e-9 for delta in simplex_table[-1][:-1]):
        return SolveResult(
            status="infeasible",
            plan=None,
            objective_value=None,
            steps=steps,
            message="Начальный базис не является двойственно допустимым (в индексной строке есть отрицательные оценки Δj < 0)."
        )

    iterations = 0
    max_iterations = 100

    while iterations < max_iterations:
        pivot_row = get_pivot_row(simplex=simplex_table)

        if pivot_row is None:
            break

        pivot_col = get_pivot_column(simplex=simplex_table, pivot_row=pivot_row)

        if pivot_col is None:
            return SolveResult(
                status='infeasible',
                plan=None,
                objective_value=None,
                steps=steps,
                message='В ведущей строке нет отрицательных элементов => многогранник решений пуст (ОДЗ пуста)!'
            )

        basis[pivot_row] = pivot_col
        recalculate_table(simplex=simplex_table, pivot_row=pivot_row, pivot_column=pivot_col)

        steps.append({"tableau": copy.deepcopy(simplex_table), "basis": list(basis)})
        iterations += 1

    if iterations >= max_iterations:
        return SolveResult(
            status="iteration_limit",
            plan=None,
            objective_value=None,
            steps=steps,
            message="Превышен лимит итераций."
        )

    num_vars = len(task['objective_coefficients'])
    plan = [0.0] * num_vars

    for row_idx, var_idx in enumerate(basis):
        if var_idx < num_vars:
            plan[var_idx] = simplex_table[row_idx][-1]

    # Восстанавливаем исходные значения для переменных с ограничением x_j <= 0
    for j in range(num_vars):
        if xi_signs[j] == '<=':
            plan[j] = -plan[j]

    objective_value = sum(c * x for c, x in zip(task['objective_coefficients'], plan))

    return SolveResult(
        status="optimal",
        plan=plan,
        objective_value=objective_value,
        steps=steps,
        message=f"Оптимальный план найден за {iterations} итераций."
    )