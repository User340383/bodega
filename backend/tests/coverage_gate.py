"""Branch-coverage gate for the core backend modules (COMP 425 Milestone 5-6: "branch coverage
still at least 70% on core modules").

    python -m pytest --cov=app --cov-branch --cov-report=json:/tmp/coverage.json
    python tests/coverage_gate.py /tmp/coverage.json [--per-module]

Why a separate gate: coverage.py's own --fail-under uses one "total" that mixes statements and
branches. This gate reads the JSON report and computes branch coverage alone, as
covered branches / measured branches, for every core module and for the core modules together.

Enforcement: exit code 1 when the core modules together are below the threshold. Every core
module below it is named with its missing branches ("BELOW 70%"), never hidden. With --per-module,
each core module must also meet the threshold on its own; CI turns it on once every module does
(docs/TRACEABILITY.md lists the modules still below and their owners).

Core modules: every module under app/ that implements a requirement or the API contract. Only the
two opt-in development seed scripts are not core; they never run in production. They are still
listed in the report so that nothing is hidden. A module with no branches is reported and passes.
"""
import json
import sys
from pathlib import PurePosixPath

THRESHOLD = 70.0
NOT_CORE = {"seed.py": "opt-in development data script; never runs in production",
            "seed_analysis.py": "opt-in development data script; never runs in production"}


def _percent(covered, total):
    return 100.0 * covered / total if total else 100.0


def evaluate(report: dict, per_module: bool = False) -> dict:
    rows = []
    for path, data in sorted(report["files"].items()):
        name = PurePosixPath(path.replace("\\", "/")).name
        summary = data["summary"]
        if "num_branches" not in summary:
            raise SystemExit("The report has no branch data: run pytest with --cov-branch.")
        rows.append({
            "module": f"app/{name}", "core": name not in NOT_CORE,
            "statements": summary["num_statements"], "statementsCovered": summary["covered_lines"],
            "branches": summary["num_branches"], "branchesCovered": summary["covered_branches"],
            "branchesPartial": summary["num_partial_branches"],
            "branchPercent": _percent(summary["covered_branches"], summary["num_branches"]),
            "missingBranches": [f"{a}->{'exit' if b < 0 else b}" for a, b in data.get("missing_branches", [])],
        })
    core = [row for row in rows if row["core"]]
    total_branches = sum(row["branches"] for row in core)
    covered_branches = sum(row["branchesCovered"] for row in core)
    below = [row["module"] for row in core if row["branchPercent"] < THRESHOLD]
    aggregate = _percent(covered_branches, total_branches)
    return {
        "rows": rows, "threshold": THRESHOLD,
        "coreBranches": total_branches, "coreBranchesCovered": covered_branches,
        "coreBranchPercent": aggregate,
        "coreStatementPercent": _percent(sum(r["statementsCovered"] for r in core), sum(r["statements"] for r in core)),
        "belowThreshold": below, "perModule": per_module,
        "passed": bool(core) and aggregate >= THRESHOLD and not (per_module and below),
    }


def render(result: dict) -> str:
    lines = [f"{'module':24s} {'core':4s} {'stmts':>6s} {'stmt%':>6s} {'branches':>9s} {'partial':>7s} {'branch%':>8s}"]
    for row in result["rows"]:
        lines.append(f"{row['module']:24s} {'yes' if row['core'] else 'no':4s} {row['statements']:6d} "
                     f"{_percent(row['statementsCovered'], row['statements']):6.1f} "
                     f"{row['branchesCovered']:4d}/{row['branches']:<4d} {row['branchesPartial']:7d} {row['branchPercent']:8.1f}")
    scope = "each core module and all core modules together" if result["perModule"] else "all core modules together"
    lines.append(f"Core modules: branch coverage {result['coreBranchPercent']:.1f}% "
                 f"({result['coreBranchesCovered']}/{result['coreBranches']} branches); statement coverage "
                 f"{result['coreStatementPercent']:.1f}%. Enforced: {result['threshold']:.0f}% for {scope}.")
    for name, reason in NOT_CORE.items():
        lines.append(f"Not core: app/{name} ({reason}).")
    for row in result["rows"]:
        if row["module"] in result["belowThreshold"]:
            lines.append(f"BELOW {result['threshold']:.0f}%: {row['module']} {row['branchPercent']:.1f}%, "
                         f"missing branches {', '.join(row['missingBranches'])}")
    lines.append("BRANCH COVERAGE GATE: " + ("PASS" if result["passed"] else "FAIL"))
    return "\n".join(lines)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    per_module = "--per-module" in argv
    paths = [arg for arg in argv if arg != "--per-module"]
    if len(paths) != 1:
        raise SystemExit("usage: python tests/coverage_gate.py <coverage.json> [--per-module]")
    with open(paths[0], encoding="utf-8") as handle:
        result = evaluate(json.load(handle), per_module=per_module)
    print(render(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
