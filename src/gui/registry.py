"""Реестр методов: тетради на полке. Модули ищутся по имени файла в src.methods.*,
поэтому не важно, в какой подпапке лежит конкретный метод."""
import importlib
import pkgutil

from . import render_lp, render_transport
from .forms import LPForm, TransportForm


def find_module(name: str):
    import src.methods as pkg
    for info in pkgutil.walk_packages(pkg.__path__, pkg.__name__ + "."):
        if info.name.rsplit(".", 1)[-1] == name:
            return importlib.import_module(info.name)
    raise ImportError(f"Не найден модуль {name} в src.methods")


EX_MAX = {"objective_coefficients": [1, 3], "constraint_matrix": [[-1, 2], [1, 2], [1, -1]],
          "constraint_signs": ["<=", "<=", "<="], "right_sides": [2, 8, 3], "maximize": True,
          "plan": [3, 2.5]}
EX_MIN = {"objective_coefficients": [2, 3], "constraint_matrix": [[1, 1], [1, 3]],
          "constraint_signs": [">=", ">="], "right_sides": [4, 6], "maximize": False}
EX_EQ = {"objective_coefficients": [1, 2, 0], "constraint_matrix": [[1, 1, 1], [1, -1, 0]],
         "constraint_signs": ["=", ">="], "right_sides": [6, 1], "maximize": True}
EX_TR = {"tariffs": [[4, 8, 10, 5], [4, 6, 2, 3], [4, 4, 6, 5]], "supplies": [160, 30, 90],
         "demands": [100, 40, 80, 60]}


def _primal(form, title, module, func):
    def run():
        task = form.get_task()
        res = getattr(find_module(module), func)(task)
        return render_lp.primal_blocks(task, res, title)
    return run


def make_methods():
    """Список тетрадей: (название, цвет обложки, форма ввода, функция решения -> блоки)."""
    methods = []

    def add(title, sub, cover, form, runner):
        methods.append({"title": title, "sub": sub, "cover": cover, "form": form, "run": runner})

    f = LPForm(EX_MAX, title="Прямой симплекс-метод")
    add("Прямой симплекс", "max / min, ≤ ≥ =", "#3b6fc4", f, _primal(f, "Прямой симплекс-метод", "primal_simplex", "solve_primal_simplex"))

    f = LPForm(EX_EQ, title="Метод искусственного базиса")
    add("Искусственный базис", "знаки ≥ и =", "#2f9e6a", f, _primal(f, "Метод искусственного базиса", "artificial_basis", "solve_artificial_basis"))

    f = LPForm(EX_MIN, title="Двойственный симплекс-метод")

    def run_dual(f=f):
        task = f.get_task()
        res = find_module("dual_simplex").solve_dual_simplex(task)
        return render_lp.dual_blocks(task, res)
    add("Двойственный симплекс", "b < 0, Δ ≥ 0", "#c9473f", f, run_dual)

    f = LPForm(EX_MAX, title="Прямая и двойственная задачи",
               ways=[("formula", "способ 1: формула Δj"), ("inverse", "способ 2: обратная матрица")])

    def run_sim(f=f):
        task = f.get_task()
        res = find_module("simultaneous").solve_primal_dual(task)
        return render_lp.simultaneous_blocks(task, res, f.get_way())
    add("Прямая + двойственная", "решаем одновременно", "#8a53b5", f, run_sim)

    f = LPForm(EX_MAX, with_plan=True, title="Проверка плана на оптимальность")

    def run_check(f=f):
        task, plan = f.get_task(), f.get_plan()
        mod = find_module("optimality")
        return render_lp.check_blocks(task, plan, mod.check_plan_optimality(task, plan), mod)
    add("Проверка плана", "оптимален ли план?", "#e08a1c", f, run_check)

    f = TransportForm(EX_TR)

    def run_tr(f=f):
        task, meth = f.get_task(), f.get_method()
        res = find_module("transportation").solve_transport_task(task, meth)
        return render_transport.transport_blocks(res, meth)
    add("Транспортная задача", "метод потенциалов", "#d6336c", f, run_tr)
    return methods
