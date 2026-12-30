#!/usr/bin/env python3
"""linecov.py - line (statement) coverage without installing anything.

Runs your unittest suite and reports which statements of the package ran.
Run from your repository root:

  python tools/linecov.py                       coverage of refund_engine/ using tests/
  python tools/linecov.py --out reports/coverage_after.txt

A statement counts as covered if any of its lines produced a trace event.
Docstrings are not counted. Lines that end with `# pragma: no cover` are
not counted. Standard library only (Python 3.9+). If you prefer, coverage.py
(pip install coverage) gives the same kind of report.
"""
import argparse
import ast
import io
import sys
import threading
import unittest
from pathlib import Path


def statements(path: Path):
    """Map first line -> set of lines that count as 'this statement ran'."""
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    lines = source.splitlines()
    skip = {i for i, text in enumerate(lines, start=1) if "pragma: no cover" in text}
    result = {}

    def is_docstring(node, parent_body):
        return (parent_body and node is parent_body[0] and isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str))

    def walk(body):
        for node in body:
            if is_docstring(node, body) or node.lineno in skip:
                continue
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                first = min([d.lineno for d in node.decorator_list] + [node.lineno])
                result[node.lineno] = set(range(first, node.lineno + 1))
                walk(node.body)
            elif hasattr(node, "body") and isinstance(node.body, list):
                header_end = node.body[0].lineno - 1 if node.body else node.lineno
                result[node.lineno] = set(range(node.lineno, max(node.lineno, header_end) + 1))
                walk(node.body)
                for field in ("orelse", "finalbody"):
                    walk(getattr(node, field, []) or [])
                for handler in getattr(node, "handlers", []) or []:
                    result[handler.lineno] = {handler.lineno}
                    walk(handler.body)
            else:
                end = getattr(node, "end_lineno", node.lineno) or node.lineno
                result[node.lineno] = set(range(node.lineno, end + 1))

    walk(tree.body)
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--package", default="refund_engine")
    ap.add_argument("--tests", default="tests")
    ap.add_argument("--out", help="also write the report to this file")
    args = ap.parse_args(argv)

    root = Path.cwd()
    package = (root / args.package).resolve()
    if not package.is_dir():
        print(f"Cannot find '{args.package}' in {root}. Run this from your repository root.")
        return 1
    if args.package in sys.modules:
        print("The package is already imported; run this tool in a fresh Python process.")
        return 1
    sys.path.insert(0, str(root))
    files = sorted(p for p in package.rglob("*.py") if "__pycache__" not in p.parts)
    wanted = {str(p.resolve()).lower(): p for p in files}
    executed = {p: set() for p in files}

    def tracer(frame, event, arg):
        target = wanted.get(str(Path(frame.f_code.co_filename).resolve()).lower()) if frame.f_code.co_filename else None
        if target is None:
            return None

        def local(frame, event, arg):
            if event == "line":
                executed[target].add(frame.f_lineno)
            return local

        executed[target].add(frame.f_lineno)
        return local

    sys.settrace(tracer)
    threading.settrace(tracer)
    try:
        suite = unittest.TestLoader().discover(start_dir=args.tests, top_level_dir=str(root))
        result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    finally:
        sys.settrace(None)
        threading.settrace(None)

    report = io.StringIO()
    report.write(f"Tests run: {result.testsRun}  failures: {len(result.failures)}  errors: {len(result.errors)}"
                 f"  expected failures: {len(result.expectedFailures)}\n\n")
    report.write(f"{'File':<34}{'Stmts':>7}{'Miss':>7}{'Cover':>8}   Missing lines\n")
    tot_s = tot_m = 0
    for path in files:
        stmts = statements(path)
        missing = sorted(first for first, span in stmts.items() if not (span & executed[path]))
        tot_s += len(stmts)
        tot_m += len(missing)
        cover = 100.0 * (len(stmts) - len(missing)) / len(stmts) if stmts else 100.0
        name = path.relative_to(root).as_posix()
        report.write(f"{name:<34}{len(stmts):>7}{len(missing):>7}{cover:>7.1f}%   {', '.join(map(str, missing))}\n")
    total_cover = 100.0 * (tot_s - tot_m) / tot_s if tot_s else 100.0
    report.write(f"{'TOTAL':<34}{tot_s:>7}{tot_m:>7}{total_cover:>7.1f}%\n")
    text = report.getvalue()
    print(text, end="")
    if args.out:
        out = root / args.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    if result.failures or result.errors:
        print("\nNote: some tests failed or errored. Coverage is still reported.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
