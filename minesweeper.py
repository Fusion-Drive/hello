import argparse
import math
import re
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from selenium import webdriver
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

WAIT_TIMEOUT = 20
ACTION_DELAY = 0.03
CLOSE_DELAY = 10

CELLS_SELECTOR = "#AreaBlock .cell"


def configure_output():
    """Чтобы русский текст не ронял программу в консоли с кодировкой cp866."""
    for stream in (sys.stdout, sys.stderr):
        try:
            if not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="replace")
            else:
                stream.reconfigure(errors="replace")
        except Exception:
            pass


configure_output()

LEVELS = {
    "beginner": {"title": "Beginner", "start_id": 1, "width": 9, "height": 9, "mines": 10},
    "intermediate": {"title": "Intermediate", "start_id": 2, "width": 16, "height": 16, "mines": 40},
    "expert": {"title": "Expert", "start_id": 3, "width": 30, "height": 16, "mines": 99},
}

READ_BOARD_JS = r"""
var face = document.getElementById('top_area_face');
var cells = Array.from(document.querySelectorAll(arguments[0])).map(function (c) {
    return {
        id: c.id,
        cls: c.className,
        x: c.dataset ? c.dataset.x : null,
        y: c.dataset ? c.dataset.y : null
    };
});
return {face: face ? face.className : '', cells: cells};
"""

STABLE_JS = r"""
var face = document.getElementById('top_area_face');
var cells = document.querySelectorAll(arguments[0]);
var opened = 0, flags = 0;
for (var i = 0; i < cells.length; i++) {
    var cls = cells[i].className;
    if (cls.indexOf('hdd_opened') !== -1) opened++;
    if (cls.indexOf('hdd_flag') !== -1) flags++;
}
return (face ? face.className : '') + '|' + cells.length + '|' + opened + '|' + flags;
"""

FRESH_BOARD_JS = r"""
var expected = arguments[0];
var selector = arguments[1];
var face = document.getElementById('top_area_face');
var cells = document.querySelectorAll(selector);
if (!face || cells.length !== expected) { return false; }
if (face.className.indexOf('hdd_top-area-face-unpressed') === -1) { return false; }
for (var i = 0; i < cells.length; i++) {
    if (cells[i].className.indexOf('hdd_closed') === -1) { return false; }
}
return true;
"""

HIDE_OVERLAYS_JS = r"""
var selectors = ['.overlay', '.modal', '.loading', '.popup', '.cookie-banner',
                 '.ads', '.advert', '.notification'];
var hidden = 0;
selectors.forEach(function (sel) {
    document.querySelectorAll(sel).forEach(function (el) {
        if (el.style) { el.style.display = 'none'; hidden++; }
    });
});
return hidden;
"""


@dataclass
class Cell:
    x: int
    y: int
    opened: bool
    closed: bool
    flagged: bool
    number: Optional[int]

    @property
    def hidden(self):
        return self.closed and not self.flagged


@dataclass
class Board:
    width: int
    height: int
    total_mines: int
    face: str
    cells: Dict[Tuple[int, int], Cell]

    def neighbors(self, x, y):
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = x + dx, y + dy
                if 0 <= nx < self.width and 0 <= ny < self.height:
                    yield nx, ny

    def hidden(self):
        return {pos for pos, cell in self.cells.items() if cell.hidden}

    def flags(self):
        return {pos for pos, cell in self.cells.items() if cell.flagged}

    def status(self):
        tokens = self.face.split()
        if "hdd_top-area-face-win" in tokens:
            return "win"
        if "hdd_top-area-face-lose" in tokens:
            return "lose"
        if not self.hidden():
            return "win"
        return "playing"

    def opened_count(self):
        return sum(1 for cell in self.cells.values() if cell.opened)


# ---------------------------------------------------------------------------
# Чтение поля и действия в браузере
# ---------------------------------------------------------------------------

def parse_coords(item):
    """Извлекает координаты из id ('cell_x_y') или из data-x/data-y."""
    pattern = re.compile(r"^cell_(\d+)_(\d+)$")
    match = pattern.match(item.get("id") or "")
    if match:
        return int(match.group(1)), int(match.group(2))
    x = item.get("x")
    y = item.get("y")
    if x is not None and y is not None:
        try:
            return int(x), int(y)
        except (TypeError, ValueError):
            return None
    return None


def read_board(driver, total_mines):
    raw = driver.execute_script(READ_BOARD_JS, CELLS_SELECTOR)
    cells = {}
    for item in raw.get("cells", []):
        coords = parse_coords(item)
        if coords is None:
            continue
        x, y = coords
        tokens = set((item.get("cls") or "").split())
        opened = "hdd_opened" in tokens
        closed = "hdd_closed" in tokens
        flagged = "hdd_flag" in tokens
        number = None
        for token in tokens:
            if token.startswith("hdd_type"):
                try:
                    value = int(token[len("hdd_type"):])
                except ValueError:
                    continue
                if 0 <= value <= 8:
                    number = value
        cells[(x, y)] = Cell(x, y, opened, closed, flagged, number)

    if not cells:
        raise RuntimeError(
            "Поле сапёра не найдено на странице (селектор %r вернул 0 клеток)"
            % CELLS_SELECTOR
        )

    width = max(x for x, _ in cells) + 1
    height = max(y for _, y in cells) + 1
    return Board(width, height, total_mines, raw.get("face") or "", cells)


def wait_board_stable(driver, timeout=8.0, interval=0.05, needed=3):
    """Ждёт, пока число открытых клеток и флагов перестанет меняться."""
    state = {"sig": None, "same": 0}

    def is_stable(d):
        sig = d.execute_script(STABLE_JS, CELLS_SELECTOR)
        if sig == state["sig"]:
            state["same"] += 1
        else:
            state["sig"] = sig
            state["same"] = 0
        return state["same"] >= needed

    try:
        WebDriverWait(driver, timeout, poll_frequency=interval).until(is_stable)
    except TimeoutException:
        pass


def wait_fresh_game(driver, level, timeout=WAIT_TIMEOUT):
    """Ждёт, пока на странице будет свежее нетронутое поле нужного размера."""
    cfg = LEVELS[level]
    expected = cfg["width"] * cfg["height"]
    WebDriverWait(driver, timeout).until(
        lambda d: d.execute_script(FRESH_BOARD_JS, expected, CELLS_SELECTOR)
    )
    time.sleep(0.2)


def start_new_game(driver, level):
    """Открывает новую игру выбранной сложности по прямой ссылке."""
    cfg = LEVELS[level]
    driver.get("https://minesweeper.online/start/%d" % cfg["start_id"])
    WebDriverWait(driver, WAIT_TIMEOUT).until(
        EC.presence_of_element_located((By.ID, "cell_0_0"))
    )
    wait_fresh_game(driver, level)


def reset_game(driver, level):
    """Сбрасывает поле кликом по смайлику #top_area_face."""
    try:
        face = WebDriverWait(driver, WAIT_TIMEOUT).until(
            EC.element_to_be_clickable((By.ID, "top_area_face"))
        )
        driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center'});", face
        )
        driver.execute_script(HIDE_OVERLAYS_JS)
        face.click()
        wait_fresh_game(driver, level)
        return True
    except (
        TimeoutException,
        ElementClickInterceptedException,
        StaleElementReferenceException,
    ):
        try:
            start_new_game(driver, level)
        except WebDriverException:
            pass
        return False


def find_cell_element(driver, x, y):
    """Находит элемент клетки по id или по data-x/data-y."""
    try:
        return driver.find_element(By.ID, "cell_%d_%d" % (x, y))
    except WebDriverException:
        pass
    try:
        selector = '%s[data-x="%d"][data-y="%d"]' % (CELLS_SELECTOR, x, y)
        return driver.find_element(By.CSS_SELECTOR, selector)
    except WebDriverException:
        return None


def cell_element(driver, x, y):
    element = find_cell_element(driver, x, y)
    if element is None:
        raise WebDriverException("Клетка (%d,%d) не найдена" % (x, y))
    return element


def cell_is_closed(driver, x, y):
    element = cell_element(driver, x, y)
    cls = element.get_attribute("class") or ""
    return "hdd_closed" in cls, cls


def open_cell(driver, x, y):
    """Открывает закрытую клетку левым кликом и проверяет, что клик сработал."""
    for attempt in range(4):
        try:
            closed, cls = cell_is_closed(driver, x, y)
            if not closed or "hdd_flag" in cls or "question" in cls:
                return True
            element = cell_element(driver, x, y)
            driver.execute_script(
                "arguments[0].scrollIntoView({block: 'center'});", element
            )
            driver.execute_script(HIDE_OVERLAYS_JS)
            element.click()
            for _ in range(10):
                time.sleep(0.03)
                closed, cls = cell_is_closed(driver, x, y)
                if not closed:
                    return True
            # Запасной вариант: клик через JavaScript.
            driver.execute_script("arguments[0].click();", element)
            for _ in range(10):
                time.sleep(0.03)
                closed, cls = cell_is_closed(driver, x, y)
                if not closed:
                    return True
        except (
            StaleElementReferenceException,
            ElementClickInterceptedException,
            WebDriverException,
        ):
            pass
        time.sleep(0.1)
    return False


def flag_cell(driver, x, y):
    """Ставит флаг правым кликом и проверяет, что флаг появился."""
    for attempt in range(4):
        try:
            closed, cls = cell_is_closed(driver, x, y)
            if "hdd_flag" in cls:
                return True
            if not closed:
                return False
            element = cell_element(driver, x, y)
            driver.execute_script(
                "arguments[0].scrollIntoView({block: 'center'});", element
            )
            driver.execute_script(HIDE_OVERLAYS_JS)
            ActionChains(driver).context_click(element).perform()
        except (
            StaleElementReferenceException,
            ElementClickInterceptedException,
            WebDriverException,
        ):
            pass
        for _ in range(15):
            time.sleep(0.04)
            try:
                closed, cls = cell_is_closed(driver, x, y)
            except WebDriverException:
                continue
            if "hdd_flag" in cls:
                return True
            if "question" in cls:
                try:
                    ActionChains(driver).context_click(
                        cell_element(driver, x, y)
                    ).perform()
                except WebDriverException:
                    pass
                break
        time.sleep(0.08)
    return False


# ---------------------------------------------------------------------------
# Логика решения
# ---------------------------------------------------------------------------

def collect_constraints(board):
    """Ограничения вида: среди клеток множества ровно need мин."""
    hidden = board.hidden()
    forced_open = set()
    forced_flag = set()
    constraints = []

    for (x, y), cell in board.cells.items():
        if not cell.opened or cell.number is None:
            continue
        neighbors = list(board.neighbors(x, y))
        unknown = frozenset(pos for pos in neighbors if pos in hidden)
        if not unknown:
            continue
        flags_around = sum(1 for pos in neighbors if board.cells[pos].flagged)
        need = cell.number - flags_around
        if need <= 0:
            forced_open |= unknown
        elif need >= len(unknown):
            forced_flag |= unknown
        else:
            constraints.append((unknown, need))

    return forced_open, forced_flag, constraints


def apply_subset_rule(constraints, forced_open, forced_flag):
    """Если множество A входит в B, то разница B-A содержит b-a мин."""
    constraints = list(set(constraints))
    changed = True
    while changed:
        changed = False
        for i, (a_set, a_need) in enumerate(constraints):
            for j, (b_set, b_need) in enumerate(constraints):
                if i == j or not a_set < b_set:
                    continue
                diff = b_set - a_set
                need = b_need - a_need
                if need == 0:
                    new_open = diff - forced_open
                    if new_open:
                        forced_open |= new_open
                        changed = True
                elif need == len(diff):
                    new_flags = diff - forced_flag
                    if new_flags:
                        forced_flag |= new_flags
                        changed = True


def split_components(constraints):
    """Разбивает ограничения на независимые компоненты по общим клеткам."""
    var_to_constraints = defaultdict(list)
    for index, (variables, _) in enumerate(constraints):
        for pos in variables:
            var_to_constraints[pos].append(index)

    seen = set()
    components = []
    for index in range(len(constraints)):
        if index in seen:
            continue
        stack = [index]
        seen.add(index)
        comp_constraints = []
        comp_variables = set()
        while stack:
            current = stack.pop()
            comp_constraints.append(constraints[current])
            variables, _ = constraints[current]
            comp_variables |= variables
            for pos in variables:
                for neighbor_index in var_to_constraints[pos]:
                    if neighbor_index not in seen:
                        seen.add(neighbor_index)
                        stack.append(neighbor_index)
        components.append((comp_variables, comp_constraints))
    return components


def enumerate_component(variables, constraints, node_limit=400000, solution_limit=200000):
    """Перебирает все допустимые расстановки мин в компоненте."""
    degree = Counter()
    for variables_set, _ in constraints:
        for pos in variables_set:
            degree[pos] += 1
    variables = sorted(variables, key=lambda p: (-degree[p], p))
    index = {pos: i for i, pos in enumerate(variables)}
    prepared = []
    for variables_set, need in constraints:
        if need < 0 or need > len(variables_set):
            return None
        prepared.append((tuple(index[pos] for pos in variables_set), need))

    n = len(variables)
    var_to_constraints = [[] for _ in range(n)]
    for ci, (indices, _) in enumerate(prepared):
        for i in indices:
            var_to_constraints[i].append(ci)

    assigned_count = [0] * len(prepared)
    assigned_mines = [0] * len(prepared)
    assignment = [0] * n
    solutions = []
    nodes = 0
    aborted = False

    def dfs(i):
        nonlocal nodes, aborted
        if aborted:
            return
        if i == n:
            solutions.append(tuple(assignment))
            if len(solutions) > solution_limit:
                aborted = True
            return
        for value in (0, 1):
            nodes += 1
            if nodes > node_limit:
                aborted = True
                return
            assignment[i] = value
            ok = True
            for ci in var_to_constraints[i]:
                assigned_count[ci] += 1
                assigned_mines[ci] += value
                indices, need = prepared[ci]
                left = len(indices) - assigned_count[ci]
                if assigned_mines[ci] > need or assigned_mines[ci] + left < need:
                    ok = False
            if ok:
                dfs(i + 1)
            for ci in var_to_constraints[i]:
                assigned_count[ci] -= 1
                assigned_mines[ci] -= value
            if aborted:
                return

    dfs(0)
    if aborted:
        return None
    return variables, solutions


def component_stats(result):
    """Статистика по решениям компонента: сколько раз каждая клетка - мина."""
    variables = result["variables"]
    solutions = result["solutions"]
    total = len(solutions)
    counts = [0] * len(variables)
    for solution in solutions:
        for i, value in enumerate(solution):
            if value:
                counts[i] += 1
    return counts, total


def convolve_distributions(distributions, max_sum):
    """Свёртка распределений по числу мин (суммы больше max_sum отбрасываются)."""
    result = {0: 1}
    for dist in distributions:
        new_result = defaultdict(int)
        for first_sum, first_count in result.items():
            for second_sum, second_count in dist.items():
                total = first_sum + second_sum
                if total <= max_sum and second_count:
                    new_result[total] += first_count * second_count
        result = dict(new_result)
    return result


def exact_global_analysis(results, outside, remaining):
    """Точный учёт общего числа оставшихся мин."""
    to_open = set()
    to_flag = set()
    risks = {}

    dists = []
    for result in results:
        dists.append(Counter(sum(solution) for solution in result["solutions"]))

    outside_count = len(outside)
    outside_dist = {
        k: math.comb(outside_count, k)
        for k in range(0, min(outside_count, remaining) + 1)
    }

    total_dist = convolve_distributions(dists + [outside_dist], remaining)
    total_ways = total_dist.get(remaining, 0)
    if total_ways == 0:
        raise RuntimeError(
            "Несогласованное состояние поля: проверьте расстановку флагов"
        )

    for idx, result in enumerate(results):
        variables = result["variables"]
        others = [dists[j] for j in range(len(results)) if j != idx]
        others.append(outside_dist)
        other_dist = convolve_distributions(others, remaining)

        mine_by_total = defaultdict(lambda: [0] * len(variables))
        for solution in result["solutions"]:
            mines = sum(solution)
            if not other_dist.get(remaining - mines):
                continue
            row = mine_by_total[mines]
            for i, value in enumerate(solution):
                if value:
                    row[i] += 1

        mine_ways = [0] * len(variables)
        for mines, row in mine_by_total.items():
            weight = other_dist.get(remaining - mines, 0)
            for i, count in enumerate(row):
                mine_ways[i] += count * weight

        for i, pos in enumerate(variables):
            ways = mine_ways[i]
            if ways == 0:
                to_open.add(pos)
            elif ways == total_ways:
                to_flag.add(pos)
            else:
                risks[pos] = ways / float(total_ways)

    if outside:
        comp_dist = convolve_distributions(dists, remaining)
        outside_weights = {}
        for k in range(0, min(outside_count, remaining) + 1):
            ways = math.comb(outside_count, k) * comp_dist.get(remaining - k, 0)
            if ways:
                outside_weights[k] = ways

        min_outside = min(outside_weights)
        max_outside = max(outside_weights)
        if max_outside == 0:
            to_open |= set(outside)
        elif min_outside == outside_count:
            to_flag |= set(outside)
        else:
            expected_outside = sum(
                k * ways for k, ways in outside_weights.items()
            ) / float(total_ways)
            probability = expected_outside / outside_count
            for pos in outside:
                risks[pos] = probability

    return to_open, to_flag, risks


def analyze_board(board):
    """Возвращает (открыть, флаги, данные_для_угадывания)."""
    hidden = board.hidden()
    flagged = board.flags()
    remaining = board.total_mines - len(flagged)
    to_open = set()
    to_flag = set()

    if not hidden:
        return to_open, to_flag, None
    if remaining <= 0:
        return set(hidden), to_flag, None
    if remaining >= len(hidden):
        return to_open, set(hidden), None

    forced_open, forced_flag, constraints = collect_constraints(board)
    to_open |= forced_open
    to_flag |= forced_flag
    if constraints:
        apply_subset_rule(constraints, to_open, to_flag)
    to_open &= hidden
    to_flag &= hidden
    to_open -= to_flag
    if to_open or to_flag:
        return to_open, to_flag, None

    if not constraints:
        info = {"free": set(hidden), "remaining": remaining, "outside": set(hidden)}
        return to_open, to_flag, info

    unique_constraints = list(set(constraints))
    components = split_components(unique_constraints)
    results = []
    aborted = False

    for variables, comp_constraints in components:
        enumerated = None
        if len(variables) <= 27:
            enumerated = enumerate_component(variables, comp_constraints)
        if enumerated is None:
            aborted = True
            results.append({
                "variables": sorted(variables),
                "solutions": None,
                "total": 0,
                "aborted": True,
            })
            continue
        vars_list, solutions = enumerated
        results.append({
            "variables": vars_list,
            "solutions": solutions,
            "total": len(solutions),
            "aborted": False,
        })

    frontier = set()
    for result in results:
        frontier.update(result["variables"])
    outside = hidden - frontier

    if not aborted:
        exact_open, exact_flag, risks = exact_global_analysis(
            results, outside, remaining
        )
        to_open |= exact_open
        to_flag |= exact_flag
    else:
        risks = {}
        aborted_vars = set()
        expected_known = 0.0
        for result in results:
            if result["aborted"]:
                aborted_vars.update(result["variables"])
                for pos in result["variables"]:
                    risks[pos] = 0.0
                continue
            counts, total = component_stats(result)
            for i, count in enumerate(counts):
                if count == 0:
                    to_open.add(result["variables"][i])
                elif count == total:
                    to_flag.add(result["variables"][i])
                risks[result["variables"][i]] = count / float(total)
            expected_known += sum(counts) / float(total)

        for variables_set, need in unique_constraints:
            ratio = need / float(len(variables_set))
            for pos in variables_set:
                if pos in aborted_vars and ratio > risks[pos]:
                    risks[pos] = ratio
        for pos in aborted_vars:
            if risks[pos] <= 0.0:
                risks[pos] = 0.5

        if outside:
            risk_outside = (remaining - expected_known) / float(len(outside))
            risk_outside = max(0.0, min(1.0, risk_outside))
            for pos in outside:
                risks[pos] = risk_outside

    to_open &= hidden
    to_flag &= hidden
    to_open -= to_flag

    info = {
        "hidden": hidden,
        "remaining": remaining,
        "risks": risks,
    }
    return to_open, to_flag, info


def estimate_risks(board, info):
    """Оценивает вероятность мины в каждой закрытой клетке (от 0 до 1)."""
    hidden = board.hidden()
    if info is None:
        info = {"free": set(hidden),
                "remaining": board.total_mines - len(board.flags())}

    if "free" in info:
        probability = info["remaining"] / float(len(hidden)) if hidden else 0.0
        return {pos: probability for pos in (info["free"] or hidden)}

    risks = dict(info.get("risks") or {})
    for pos in hidden:
        risks.setdefault(pos, 1.0)
    return risks


def choose_guess(board, info):
    """Возвращает (клетка, оценка риска) с наименьшим риском."""
    hidden = board.hidden()
    if not hidden:
        return None, 1.0

    if info is not None and "free" in info:
        candidates = info["free"] or hidden
        remaining = info.get("remaining", 0)
        risk = remaining / float(len(hidden))
        cx = (board.width - 1) / 2.0
        cy = (board.height - 1) / 2.0
        pos = min(
            candidates,
            key=lambda p: ((p[0] - cx) ** 2 + (p[1] - cy) ** 2, p[1], p[0]),
        )
        return pos, risk

    risks = estimate_risks(board, info)

    def tie_break(pos):
        x, y = pos
        opened_around = sum(
            1 for nx, ny in board.neighbors(x, y)
            if board.cells[(nx, ny)].opened
        )
        return (-opened_around, y, x)

    pos = min(hidden, key=lambda p: (risks.get(p, 1.0),) + tie_break(p))
    return pos, risks.get(pos, 1.0)


# ---------------------------------------------------------------------------
# Игровой цикл
# ---------------------------------------------------------------------------

def solve_game(driver, level, delay=ACTION_DELAY, max_steps=1000, fresh_board=True):
    cfg = LEVELS[level]
    if fresh_board:
        start_new_game(driver, level)
    else:
        reset_game(driver, level)
    time.sleep(0.2)

    cx, cy = cfg["width"] // 2, cfg["height"] // 2
    first_clicked = False
    for _ in range(5):
        if open_cell(driver, cx, cy):
            first_clicked = True
            break
        time.sleep(0.2)
    if not first_clicked:
        return "stuck"
    time.sleep(delay)
    wait_board_stable(driver)

    for step in range(1, max_steps + 1):
        board = read_board(driver, cfg["mines"])
        status = board.status()
        if status == "win":
            return "win"
        if status == "lose":
            return "lose"

        to_open, to_flag, info = analyze_board(board)

        if to_flag:
            positions = sorted(to_flag)
            print("  [флаги] %d: %s" % (
                len(positions), ", ".join("(%d,%d)" % p for p in positions[:12])
                + (" ..." if len(positions) > 12 else "")
            ), flush=True)
            for x, y in positions:
                if not flag_cell(driver, x, y):
                    return "stuck"
                if delay:
                    time.sleep(delay)
            wait_board_stable(driver)
            continue

        if to_open:
            positions = sorted(to_open)
            print("  [открыть] %d кл.: %s" % (
                len(positions), ", ".join("(%d,%d)" % p for p in positions[:12])
                + (" ..." if len(positions) > 12 else "")
            ), flush=True)
            for x, y in positions:
                if not open_cell(driver, x, y):
                    return "stuck"
                if delay:
                    time.sleep(delay)
            wait_board_stable(driver)
            continue

        guess, risk = choose_guess(board, info)
        if guess is None:
            return "stuck"
        print("  [угадать] открываю (%d,%d), оценка риска ~%d%%"
              % (guess[0], guess[1], int(round(risk * 100))), flush=True)
        if not open_cell(driver, guess[0], guess[1]):
            return "stuck"
        if delay:
            time.sleep(delay)
        wait_board_stable(driver)

    return "timeout"


def make_driver(headless):
    options = Options()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1400,1000")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36"
    )
    driver = webdriver.Chrome(options=options)
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"},
    )
    driver.set_page_load_timeout(45)
    return driver


def main():
    parser = argparse.ArgumentParser(
        description="Бот для решения сапёра на minesweeper.online"
    )
    parser.add_argument(
        "--level", choices=sorted(LEVELS), default="expert",
        help="сложность новой игры (по умолчанию expert)",
    )
    parser.add_argument(
        "--max-games", type=int, default=0,
        help="сколько игр можно сыграть; 0 - играть до победы (по умолчанию 0)",
    )
    parser.add_argument(
        "--delay", type=float, default=ACTION_DELAY,
        help="пауза между действиями в секундах (по умолчанию 0.03)",
    )
    parser.add_argument(
        "--close-delay", type=float, default=CLOSE_DELAY,
        help="пауза перед закрытием браузера в секундах (по умолчанию 10)",
    )
    parser.add_argument(
        "--headless", action="store_true",
        help="запустить Chrome без видимого окна",
    )
    args = parser.parse_args()

    cfg = LEVELS[args.level]
    print("Сложность: %s (%dx%d, %d мин)" % (
        cfg["title"], cfg["width"], cfg["height"], cfg["mines"]
    ))
    if args.max_games > 0:
        print("Попыток: до %d" % args.max_games)
    else:
        print("Попыток: до победы (без ограничения)")

    driver = make_driver(args.headless)
    won = False
    game_number = 0
    fresh_board = True
    try:
        while args.max_games <= 0 or game_number < args.max_games:
            game_number += 1
            if args.max_games > 0:
                print("\n=== Игра %d из %d ===" % (game_number, args.max_games),
                      flush=True)
            else:
                print("\n=== Игра %d ===" % game_number, flush=True)
            if not fresh_board:
                time.sleep(0.3)

            started = time.time()
            try:
                # Диагностика: сколько клеток видит бот на старте
                try:
                    raw = driver.execute_script(
                        "return document.querySelectorAll(arguments[0]).length;",
                        CELLS_SELECTOR,
                    )
                    print("  [диагностика] найдено клеток: %s" % raw, flush=True)
                except Exception:
                    pass

                result = solve_game(
                    driver, args.level,
                    delay=max(0.0, args.delay),
                    fresh_board=fresh_board,
                )
            except Exception as exc:
                elapsed = time.time() - started
                print(
                    "Сбой во время игры (%.1f с): %s: %s"
                    % (elapsed, type(exc).__name__, exc),
                    flush=True,
                )
                try:
                    driver.execute_script("return document.readyState;")
                    fresh_board = False
                    print("Нажимаю на смайлик - сбрасываю поле...", flush=True)
                except Exception:
                    print("Браузер не отвечает - перезапускаю Chrome...", flush=True)
                    try:
                        driver.quit()
                    except Exception:
                        pass
                    try:
                        driver = make_driver(args.headless)
                        fresh_board = True
                    except Exception as launch_error:
                        print("Не удалось запустить Chrome: %s" % launch_error,
                              flush=True)
                        time.sleep(3)
                continue
            elapsed = time.time() - started

            if result == "win":
                try:
                    board = read_board(driver, cfg["mines"])
                    opened, flags = board.opened_count(), len(board.flags())
                except Exception:
                    opened, flags = cfg["width"] * cfg["height"] - cfg["mines"], cfg["mines"]
                print(
                    "ПОБЕДА! Поле решено за %.1f с (открыто клеток: %d, флагов: %d)"
                    % (elapsed, opened, flags),
                    flush=True,
                )
                won = True
                break

            fresh_board = False
            if result == "lose":
                print(
                    "Проигрыш: бот открыл мину (%.1f с). "
                    "Нажимаю на смайлик - сбрасываю поле..." % elapsed,
                    flush=True,
                )
            else:
                print("Не удалось завершить игру (результат: %s). "
                      "Нажимаю на смайлик - сбрасываю поле..." % result,
                      flush=True)
    finally:
        if args.close_delay > 0:
            print("\nОкно браузера останется открытым ещё %.0f с..." % args.close_delay,
                  flush=True)
            time.sleep(args.close_delay)
        try:
            driver.quit()
        except Exception:
            pass

    return 0 if won else 1


if __name__ == "__main__":
    sys.exit(main())