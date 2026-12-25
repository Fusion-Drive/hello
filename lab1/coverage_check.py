"""Проверка покрытия строк lb1.py тестами (встроенный модуль trace)."""

import ast
import contextlib
import io
import os
import re
import sys
import tempfile
import trace

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)


def method_ranges(source):
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "Tasks":
            return [
                (item.name, item.lineno, item.end_lineno)
                for item in node.body
                if isinstance(item, ast.FunctionDef)
            ]
    return []


def main():
    import pytest

    tracer = trace.Trace(count=1, trace=0, ignoredirs=[sys.prefix, sys.exec_prefix])
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        tracer.runfunc(pytest.main, ["-q", "-p", "no:cacheprovider", "test_lb1.py"])
    results = tracer.results()
    coverdir = tempfile.mkdtemp(prefix="trace_cover_")
    results.write_results(show_missing=True, summary=False, coverdir=coverdir)

    source_path = os.path.join(HERE, "lb1.py")
    source = open(source_path, encoding="utf-8").read()
    lines = open(os.path.join(coverdir, "lb1.cover"), encoding="utf-8").read().splitlines()

    counts = {}
    for number, line in enumerate(lines, start=1):
        match = re.match(r"^\s*(\d+|>>>>>>):", line)
        if match:
            token = match.group(1)
            counts[number] = 0 if token == ">>>>>>" else int(token)

    print("Отчёт о покрытии строк (встроенный модуль trace)")
    print("Файл: lb1.py")
    print()
    header = f"{'Метод':<15}{'Инструкций':>11}{'Покрыто':>9}{'Пропущено':>11}{'Покрытие':>10}"
    print(header)
    print("-" * len(header))
    total = covered_total = 0
    for name, start, end in method_ranges(source):
        numbers = [n for n in counts if start <= n <= end]
        covered = [n for n in numbers if counts[n] > 0]
        missed = len(numbers) - len(covered)
        total += len(numbers)
        covered_total += len(covered)
        percent = 100.0 * len(covered) / len(numbers) if numbers else 0.0
        print(f"{name:<15}{len(numbers):>11}{len(covered):>9}{missed:>11}{percent:>9.1f}%")
    print("-" * len(header))
    print(f"{'ИТОГО':<15}{total:>11}{covered_total:>9}{total - covered_total:>11}{100.0 * covered_total / total:>9.1f}%")
    print()
    summary = [line for line in buf.getvalue().splitlines() if "passed" in line or "failed" in line]
    print("pytest:", summary[-1] if summary else "нет данных")


if __name__ == "__main__":
    main()
