#!/usr/bin/env python3
"""mutate.py - a small mutation-testing tool. Standard library only (Python 3.9+).

A *mutant* is a copy of the code with one small deliberate change, for
example `>=` turned into `>`. If your tests fail on the mutant, the mutant is
KILLED (good: your tests noticed the change). If your tests still pass, the
mutant SURVIVED (your tests would not notice that bug).

Run these from your repository root (the folder that holds refund_engine/ and tests/):

  python tools/mutate.py --list                 list every mutant, do not run anything
  python tools/mutate.py --show M017            show one mutant's change in context
  python tools/mutate.py                        run all mutants, write reports/mutation_report.csv
  python tools/mutate.py --out reports/mutation_before.csv
  python tools/mutate.py --only M017,M023       run selected mutants and print the test output
  python tools/mutate.py --cmd "python -m pytest -q -x"   use pytest instead of unittest

Mutation operators:
  ROR-B  relational boundary   <  <-> <=,  >  <-> >=
  ROR-N  relational negation   <  ->  >=,  == -> !=,  in -> not in, ...
  AOR    arithmetic            +  <-> -,   *  <-> //,  / -> *,  % -> //
  CRP    constant              integer n -> n + 1,  True <-> False
  LCR    logical               and <-> or
  UOI    remove `not`          not x -> x
  CALL   swap built-in         max <-> min

Lines that end with `# pragma: no mutate` are skipped. Mutant ids stay the
same as long as the code under test does not change.
"""
import argparse
import ast
import csv
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BOUNDARY = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt}
NEGATE = {ast.Lt: ast.GtE, ast.LtE: ast.Gt, ast.Gt: ast.LtE, ast.GtE: ast.Lt,
          ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In,
          ast.Is: ast.IsNot, ast.IsNot: ast.Is}
ARITH = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.FloorDiv, ast.FloorDiv: ast.Mult,
         ast.Div: ast.Mult, ast.Mod: ast.FloorDiv}
SWAP_CALLS = {"max": "min", "min": "max"}
IGNORE = shutil.ignore_patterns(".git", "__pycache__", "*.pyc", ".venv", "venv", "env", "reports",
                                "node_modules", ".tmp", ".pytest_cache", ".mypy_cache")


def short(text, width=70):
    text = " ".join(text.split())
    return text if len(text) <= width else text[: width - 3] + "..."


class Mutator(ast.NodeTransformer):
    """Walks a module in a fixed order. Lists mutation sites, or applies one of them."""

    def __init__(self, skip_lines, target=None):
        self.skip_lines = skip_lines
        self.target = target
        self.count = 0
        self.sites = []
        self.done = False

    def _offer(self, node, operator, candidate):
        index = self.count
        self.count += 1
        self.sites.append((node.lineno, node.col_offset, operator,
                           short(ast.unparse(node)), short(ast.unparse(candidate))))
        if index == self.target:
            self.done = True
            return ast.copy_location(candidate, node)
        return None

    def _skip(self, node):
        return self.done or getattr(node, "lineno", None) in self.skip_lines

    def visit_Compare(self, node):
        if not self._skip(node):
            for i, op in enumerate(node.ops):
                for operator, table in (("ROR-B", BOUNDARY), ("ROR-N", NEGATE)):
                    if type(op) in table:
                        ops = list(node.ops)
                        ops[i] = table[type(op)]()
                        hit = self._offer(node, operator, ast.Compare(node.left, ops, node.comparators))
                        if hit is not None:
                            return hit
        return self.generic_visit(node)

    def visit_BinOp(self, node):
        if not self._skip(node) and type(node.op) in ARITH:
            hit = self._offer(node, "AOR", ast.BinOp(node.left, ARITH[type(node.op)](), node.right))
            if hit is not None:
                return hit
        return self.generic_visit(node)

    def visit_AugAssign(self, node):
        if not self._skip(node) and type(node.op) in ARITH:
            hit = self._offer(node, "AOR", ast.AugAssign(node.target, ARITH[type(node.op)](), node.value))
            if hit is not None:
                return hit
        return self.generic_visit(node)

    def visit_BoolOp(self, node):
        if not self._skip(node):
            new_op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
            hit = self._offer(node, "LCR", ast.BoolOp(new_op, node.values))
            if hit is not None:
                return hit
        return self.generic_visit(node)

    def visit_UnaryOp(self, node):
        if not self._skip(node) and isinstance(node.op, ast.Not):
            hit = self._offer(node, "UOI", node.operand)
            if hit is not None:
                return hit
        return self.generic_visit(node)

    def visit_Call(self, node):
        if not self._skip(node) and isinstance(node.func, ast.Name) and node.func.id in SWAP_CALLS:
            func = ast.Name(SWAP_CALLS[node.func.id], ast.Load())
            hit = self._offer(node, "CALL", ast.Call(func, node.args, node.keywords))
            if hit is not None:
                return hit
        return self.generic_visit(node)

    def visit_Constant(self, node):
        if self._skip(node):
            return node
        if isinstance(node.value, bool):
            hit = self._offer(node, "CRP", ast.Constant(not node.value))
            return hit if hit is not None else node
        if isinstance(node.value, int):
            hit = self._offer(node, "CRP", ast.Constant(node.value + 1))
            return hit if hit is not None else node
        return node


def pragma_lines(source):
    return {i for i, line in enumerate(source.splitlines(), start=1) if "pragma: no mutate" in line}


def module_files(package: Path):
    return sorted(p for p in package.rglob("*.py") if p.name != "__init__.py" and "__pycache__" not in p.parts)


def collect(root: Path, package: Path):
    mutants = []
    for path in module_files(package):
        source = path.read_text(encoding="utf-8")
        m = Mutator(pragma_lines(source))
        m.visit(ast.parse(source))
        for local, (line, col, operator, before, after) in enumerate(m.sites):
            mutants.append({"file": path.relative_to(root).as_posix(), "local": local, "line": line,
                            "col": col, "operator": operator, "original": before, "mutant": after})
    for n, mut in enumerate(mutants, start=1):
        mut["id"] = f"M{n:03d}"
    return mutants


def mutated_source(root: Path, mut):
    source = (root / mut["file"]).read_text(encoding="utf-8")
    tree = ast.parse(source)
    m = Mutator(pragma_lines(source), target=mut["local"])
    tree = m.visit(tree)
    ast.fix_missing_locations(tree)
    return ast.unparse(tree) + "\n"


def build_cmd(args):
    if args.cmd:
        parts = shlex.split(args.cmd, posix=(os.name != "nt"))
        if parts and parts[0] in ("python", "python3", "py"):
            parts[0] = sys.executable
        return parts
    return [sys.executable, "-m", "unittest", "discover", "-s", args.tests, "-t", "."]


def run_tests(workdir: Path, cmd, timeout):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    start = time.perf_counter()
    try:
        p = subprocess.run(cmd, cwd=str(workdir), capture_output=True, text=True, timeout=timeout, env=env)
        status = "passed" if p.returncode == 0 else "failed"
        return status, time.perf_counter() - start, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return "timeout", time.perf_counter() - start, ""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--package", default="refund_engine", help="package folder to mutate (default refund_engine)")
    ap.add_argument("--tests", default="tests", help="test folder for unittest discovery (default tests)")
    ap.add_argument("--cmd", help="test command to run instead of unittest discovery")
    ap.add_argument("--out", default="reports/mutation_report.csv", help="CSV report path")
    ap.add_argument("--list", action="store_true", help="list mutants and exit")
    ap.add_argument("--show", metavar="ID", help="show one mutant and exit")
    ap.add_argument("--only", metavar="IDS", help="comma-separated mutant ids to run (prints test output)")
    ap.add_argument("--workdir", help="folder for the temporary copy (default: system temp)")
    args = ap.parse_args(argv)

    root = Path.cwd()
    package = root / args.package
    if not package.is_dir():
        print(f"Cannot find the package folder '{args.package}' in {root}. Run this from your repository root.")
        return 1
    mutants = collect(root, package)
    by_id = {m["id"]: m for m in mutants}

    if args.list:
        for m in mutants:
            print(f"{m['id']}  {m['file']}:{m['line']:<4} {m['operator']:<6} {m['original']}  ->  {m['mutant']}")
        print(f"{len(mutants)} mutants")
        return 0
    if args.show:
        m = by_id.get(args.show.upper())
        if not m:
            print(f"No mutant {args.show}. Use --list.")
            return 1
        lines = (root / m["file"]).read_text(encoding="utf-8").splitlines()
        print(f"{m['id']}  {m['file']} line {m['line']}  operator {m['operator']}")
        for i in range(max(1, m["line"] - 2), min(len(lines), m["line"] + 2) + 1):
            print(f"{'>' if i == m['line'] else ' '} {i:4} | {lines[i - 1]}")
        print(f"  original: {m['original']}\n  mutant:   {m['mutant']}")
        return 0

    selected = mutants
    if args.only:
        wanted = [x.strip().upper() for x in args.only.split(",") if x.strip()]
        missing = [w for w in wanted if w not in by_id]
        if missing:
            print(f"Unknown mutant id(s): {', '.join(missing)}. Use --list.")
            return 1
        selected = [by_id[w] for w in wanted]

    cmd = build_cmd(args)
    base = Path(args.workdir).resolve() if args.workdir else None
    if base:
        base.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="mutate-", dir=str(base) if base else None))
    work = tmp / "project"
    try:
        shutil.copytree(root, work, ignore=IGNORE)
        status, seconds, output = run_tests(work, cmd, timeout=300)
        if status != "passed":
            print("Your tests do not pass on the ORIGINAL code, so mutation results would mean nothing.")
            print("Fix the tests first (mark known-defect tests with @unittest.expectedFailure).\n")
            print(output[-3000:])
            return 1
        timeout = max(10.0, seconds * 10)
        print(f"Baseline: tests pass in {seconds:.1f}s. Running {len(selected)} mutant(s)...")
        results = []
        for n, m in enumerate(selected, start=1):
            target = work / m["file"]
            original = target.read_text(encoding="utf-8")
            try:
                target.write_text(mutated_source(work, m), encoding="utf-8")
                status, seconds, output = run_tests(work, cmd, timeout)
            finally:
                target.write_text(original, encoding="utf-8")
            verdict = {"failed": "killed", "timeout": "timeout", "passed": "survived"}[status]
            results.append(dict(m, status=verdict, seconds=round(seconds, 2)))
            if args.only:
                print(f"\n=== {m['id']} {m['file']}:{m['line']} {m['operator']}: {m['original']}  ->  {m['mutant']}")
                print(f"=== {verdict.upper()}")
                print(output.strip()[-4000:])
            elif n % 10 == 0 or n == len(selected):
                print(f"  {n}/{len(selected)} done")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if not args.only:
        out = root / args.out
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["mutant_id", "file", "line", "operator", "original", "mutant", "status", "seconds"])
            for r in results:
                w.writerow([r["id"], r["file"], r["line"], r["operator"], r["original"], r["mutant"],
                            r["status"], r["seconds"]])
    killed = sum(r["status"] == "killed" for r in results)
    timeouts = sum(r["status"] == "timeout" for r in results)
    survivors = [r["id"] for r in results if r["status"] == "survived"]
    total = len(results)
    score = 100.0 * (killed + timeouts) / total if total else 0.0
    print(f"\nMutants: {total}  killed: {killed}  timeout: {timeouts}  survived: {len(survivors)}")
    print(f"Mutation score: {score:.1f}%  ((killed + timeout) / total)")
    if survivors:
        print("Survivors: " + " ".join(survivors))
    if not args.only:
        print(f"Report written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
