from src.core.problem import TransportResult, TransportTask

EPS = 1e-9


def validate_task(task: TransportTask) -> str | None:
    """Проверка входных данных."""
    tariffs = task["tariffs"]
    supplies = task["supplies"]
    demands = task["demands"]

    if not supplies or not demands:
        raise ValueError("Нужен хотя бы один поставщик и один потребитель.")

    if len(tariffs) != len(supplies):
        raise ValueError("Количество строк в тарифах должно быть равно числу поставщиков.")

    if any(len(row) != len(demands) for row in tariffs):
        raise ValueError("Количество столбцов в тарифах должно быть равно числу потребителей.")

    if any(x < 0 for x in supplies) or any(x < 0 for x in demands):
        return "Запасы и потребности не могут быть отрицательными."

    return None


def close_task(task: TransportTask) -> TransportTask:
    """Сделать задачу закрытой: добавить фиктивного поставщика/потребителя."""
    tariffs = [row[:] for row in task["tariffs"]]
    supplies = task["supplies"][:]
    demands = task["demands"][:]

    total_supply = sum(supplies)
    total_demand = sum(demands)

    if total_supply < total_demand:
        supplies.append(total_demand - total_supply)
        tariffs.append([0.0] * len(demands))
    elif total_supply > total_demand:
        demands.append(total_supply - total_demand)
        for row in tariffs:
            row.append(0.0)

    return {"tariffs": tariffs, "supplies": supplies, "demands": demands}


# ---------------------------------------------------------------------------
# Начальные планы (с журналом шагов для вывода «как в лекции»)
# ---------------------------------------------------------------------------
def _northwest(task: TransportTask):
    supplies, demands = task["supplies"][:], task["demands"][:]
    plan = [[0.0] * len(demands) for _ in supplies]
    basis, log = [], []
    i = j = 0
    while i < len(supplies) and j < len(demands):
        x = min(supplies[i], demands[j])
        plan[i][j] = x
        supplies[i] -= x
        demands[j] -= x
        if x > EPS:
            basis.append((i, j))
        log.append({"cell": [i, j], "x": x, "supply_left": supplies[i], "demand_left": demands[j]})
        if abs(supplies[i]) < EPS:
            i += 1
        if abs(demands[j]) < EPS and j < len(demands):
            j += 1
    return plan, basis, log


def _min_cost(task: TransportTask):
    supplies, demands = task["supplies"][:], task["demands"][:]
    plan = [[0.0] * len(demands) for _ in supplies]
    basis, log = [], []
    cells = sorted(((i, j) for i in range(len(supplies)) for j in range(len(demands))),
                   key=lambda c: task["tariffs"][c[0]][c[1]])
    for i, j in cells:
        if supplies[i] <= EPS or demands[j] <= EPS:
            continue
        x = min(supplies[i], demands[j])
        plan[i][j] = x
        supplies[i] -= x
        demands[j] -= x
        basis.append((i, j))
        log.append({"cell": [i, j], "x": x, "tariff": task["tariffs"][i][j],
                    "supply_left": supplies[i], "demand_left": demands[j]})
    return plan, basis, log


def northwest_corner_method(task: TransportTask):
    """Начальный план: метод северо-западного угла."""
    return _northwest(task)[0]


def min_cost_method(task: TransportTask):
    """Начальный план: метод наименьшей стоимости."""
    return _min_cost(task)[0]


def total_cost(plan: list[list[float]], tariffs: list[list[float]]) -> float:
    """Посчитать стоимость плана."""
    return sum(plan[i][j] * tariffs[i][j] for i in range(len(plan)) for j in range(len(plan[0])))


# ---------------------------------------------------------------------------
# Пополнение вырожденного плана (без циклов)
# ---------------------------------------------------------------------------
def _components(basis, m, n):
    parent = list(range(m + n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for i, j in basis:
        parent[find(i)] = find(m + j)
    return find


def _complete_basis(basis, tariffs, m, n):
    """Добавляем нулевые перевозки так, чтобы план остался ациклическим."""
    added = []
    while len(basis) < m + n - 1:
        find = _components(basis, m, n)
        free = [(tariffs[i][j], i, j) for i in range(m) for j in range(n)
                if (i, j) not in basis and find(i) != find(m + j)]
        if not free:
            break
        _, i, j = min(free)
        basis.append((i, j))
        added.append([i, j])
    return added


# ---------------------------------------------------------------------------
# Метод потенциалов
# ---------------------------------------------------------------------------
def _potentials(basis, tariffs, m, n):
    u, v = [None] * m, [None] * n
    u[0] = 0.0
    equations = [[i, j, tariffs[i][j]] for i, j in basis]
    changed = True
    while changed:
        changed = False
        for i, j in basis:
            if u[i] is not None and v[j] is None:
                v[j] = tariffs[i][j] - u[i]
                changed = True
            elif v[j] is not None and u[i] is None:
                u[i] = tariffs[i][j] - v[j]
                changed = True
    u = [0.0 if x is None else x for x in u]
    v = [0.0 if x is None else x for x in v]
    return u, v, equations


def _find_cycle(basis, i, j, m, n):
    """Единственный цикл: свободная клетка (i, j) + путь по базисным клеткам."""
    adj = {k: [] for k in range(m + n)}
    for a, b in basis:
        adj[a].append((m + b, (a, b)))
        adj[m + b].append((a, (a, b)))
    start, goal = i, m + j
    stack = [(start, [], {start})]
    while stack:
        node, path, seen = stack.pop()
        if node == goal:
            cells = [(i, j)] + path[::-1]
            return [[a, b, "+" if k % 2 == 0 else "-"] for k, (a, b) in enumerate(cells)]
        for nxt, cell in adj[node]:
            if nxt not in seen:
                stack.append((nxt, path + [cell], seen | {nxt}))
    return None


def _optimize(closed, plan, basis, steps, max_iterations=200):
    tariffs = closed["tariffs"]
    m, n = len(closed["supplies"]), len(closed["demands"])
    for k in range(max_iterations):
        u, v, eqs = _potentials(basis, tariffs, m, n)
        deltas = [[None if (i, j) in basis else tariffs[i][j] - (u[i] + v[j]) for j in range(n)]
                  for i in range(m)]
        free = [(deltas[i][j], i, j) for i in range(m) for j in range(n) if deltas[i][j] is not None]
        worst = min(free) if free else None
        step = {"step": "iteration", "iteration": k, "plan": [r[:] for r in plan],
                "basis": [list(c) for c in basis], "u": u, "v": v, "equations": eqs,
                "deltas": deltas, "cost": total_cost(plan, tariffs), "entering": None}
        if worst is None or worst[0] >= -EPS:
            step["alternative_optimum"] = any(abs(d) < EPS for d, _, _ in free)
            steps.append(step)
            return "optimal"

        _, i, j = worst
        cycle = _find_cycle(basis, i, j, m, n)
        minus = [(a, b) for a, b, s in cycle if s == "-"]
        theta = min(plan[a][b] for a, b in minus)
        ties = [(a, b) for a, b in minus if abs(plan[a][b] - theta) < EPS]
        leaving = max(ties, key=lambda c: tariffs[c[0]][c[1]])
        for a, b, s in cycle:
            plan[a][b] += theta if s == "+" else -theta
            if abs(plan[a][b]) < EPS:
                plan[a][b] = 0.0
        basis.remove(leaving)
        basis.append((i, j))
        step.update({"entering": [i, j], "cycle": cycle, "theta": theta, "leaving": list(leaving),
                     "ties": [list(t) for t in ties], "plan_after": [r[:] for r in plan]})
        steps.append(step)
    return "iteration_limit"


def solve_transport_task(task: TransportTask, method: str = "min_cost") -> TransportResult:
    """Решатель транспортной задачи: закрытие -> начальный план -> метод потенциалов.

    method: "min_cost" (наименьшая стоимость) или "northwest" (северо-западный угол).
    """
    error = validate_task(task)
    if error is not None:
        return {"status": "infeasible", "shipment_plan": None, "total_cost": None,
                "steps": [], "message": error}

    a, b = sum(task["supplies"]), sum(task["demands"])
    closed = close_task(task)
    m, n = len(closed["supplies"]), len(closed["demands"])
    steps: list[dict[str, object]] = [{
        "step": "closing", "a": a, "b": b,
        "fictive": "supplier" if a < b else "consumer" if a > b else None,
        "original": task, "task": closed,
    }]

    plan, basis, log = (_northwest if method == "northwest" else _min_cost)(closed)
    steps.append({"step": "initial_plan", "method": method, "log": log,
                  "plan": [r[:] for r in plan], "basis": [list(c) for c in basis],
                  "cost": total_cost(plan, closed["tariffs"])})

    had = len(basis)
    added = _complete_basis(basis, closed["tariffs"], m, n)
    if added:
        steps.append({"step": "fill_basis", "had": had, "need": m + n - 1, "added": added,
                      "plan": [r[:] for r in plan], "basis": [list(c) for c in basis]})

    status = _optimize(closed, plan, basis, steps)
    cost = total_cost(plan, closed["tariffs"])
    return {"status": status, "shipment_plan": plan if status == "optimal" else None,
            "total_cost": cost if status == "optimal" else None, "steps": steps,
            "message": None if status == "optimal" else "Превышен лимит итераций."}
