"""The branch-coverage gate itself: it must judge branches alone, never statements."""
import json

import pytest

from coverage_gate import evaluate, main


def module(statements, covered_lines, branches, covered_branches, partial=0, missing=()):
    return {"summary": {"num_statements": statements, "covered_lines": covered_lines, "num_branches": branches,
                        "covered_branches": covered_branches, "num_partial_branches": partial},
            "missing_branches": [list(pair) for pair in missing]}


def report(**files):
    return {"files": {f"app/{name}.py": data for name, data in files.items()}}


def test_full_statement_coverage_does_not_hide_missing_branches():
    result = evaluate(report(analysis=module(100, 100, 10, 5, partial=5, missing=[(12, 14), (30, -1)])), per_module=True)
    assert result["coreStatementPercent"] == 100.0
    assert result["coreBranchPercent"] == 50.0
    assert result["passed"] is False and result["belowThreshold"] == ["app/analysis.py"]
    assert result["rows"][0]["missingBranches"] == ["12->14", "30->exit"]


def test_exactly_70_percent_passes_and_below_fails():
    assert evaluate(report(grounding=module(10, 10, 10, 7)))["passed"] is True
    assert evaluate(report(grounding=module(10, 10, 100, 69)))["passed"] is False


def test_a_module_below_70_is_always_named_and_fails_in_per_module_mode(capsys, tmp_path):
    data = report(analysis=module(10, 10, 100, 100), guidance=module(10, 10, 10, 6, missing=[(40, 41)]))
    default = evaluate(data)
    assert default["coreBranchPercent"] == pytest.approx(106 / 110 * 100)
    assert default["belowThreshold"] == ["app/guidance.py"] and default["passed"] is True  # Total passes.
    assert evaluate(data, per_module=True)["passed"] is False
    path = tmp_path / "coverage.json"
    path.write_text(json.dumps(data))
    assert main([str(path)]) == 0
    assert "BELOW 70%: app/guidance.py 60.0%, missing branches 40->41" in capsys.readouterr().out
    assert main([str(path), "--per-module"]) == 1


def test_the_core_total_is_enforced_by_default():
    assert evaluate(report(analysis=module(10, 10, 100, 60), guidance=module(10, 10, 10, 10)))["passed"] is False


def test_only_the_seed_scripts_are_not_core_and_they_are_still_reported():
    result = evaluate(report(analysis=module(10, 10, 10, 8), seed=module(10, 0, 4, 0), seed_analysis=module(10, 0, 4, 0)))
    assert result["passed"] is True and result["coreBranches"] == 10
    assert [(row["module"], row["core"]) for row in result["rows"]] == [
        ("app/analysis.py", True), ("app/seed.py", False), ("app/seed_analysis.py", False)]


def test_a_module_without_branches_passes_and_a_report_without_branch_data_is_refused(tmp_path):
    assert evaluate(report(clock=module(5, 5, 0, 0)))["passed"] is True
    no_branches = {"files": {"app/x.py": {"summary": {"num_statements": 1, "covered_lines": 1}}}}
    with pytest.raises(SystemExit):
        evaluate(no_branches)
    path = tmp_path / "coverage.json"
    path.write_text(json.dumps(report(analysis=module(10, 10, 10, 6))))
    assert main([str(path)]) == 1
    path.write_text(json.dumps(report(analysis=module(10, 10, 10, 9))))
    assert main([str(path)]) == 0
