import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run_cli(*arguments):
    return subprocess.run([sys.executable, str(ROOT / "main.py"), *arguments],
                          cwd=ROOT, capture_output=True, text=True, timeout=30)


def test_demo_runs_end_to_end_and_replans_one_calendar_event(tmp_path):
    output = tmp_path / "demo"
    result = run_cli("demo", "--output", str(output))
    assert result.returncode == 0, result.stderr
    scenarios = json.loads((output / "scenarios.json").read_text())
    assert [plan["chosen_action"] for plan in scenarios] == ["intense", "light", "rest", "light", "intense"]
    replan = json.loads((output / "replanning.json").read_text())
    assert replan["same_event_id"] and replan["event_count"] == 1
    for name in ["struggling", "balanced", "advanced"]:
        assert (output / name / "study_plan.ics").exists()
    # Repeating the demo should still produce one event per local calendar.
    assert run_cli("demo", "--output", str(output)).returncode == 0
    assert len(json.loads((output / "struggling" / "calendar.json").read_text())) == 1


def test_exam_input_preview_and_write_with_calendar_conflict(tmp_path):
    calendar = tmp_path / "calendar.json"
    calendar.write_bytes((ROOT / "examples/calendar.json").read_bytes())
    output = tmp_path / "plan"
    arguments = ["plan", "--profile", "examples/balanced.json", "--date", "2026-12-02",
                 "--calendar-file", str(calendar), "--exam-event", "exam329", "--output", str(output)]
    preview = run_cli(*arguments)
    assert preview.returncode == 0, preview.stderr
    plan = json.loads((output / "plan.json").read_text())
    assert not plan["calendar_saved"]
    assert plan["event"]["start"]["dateTime"].startswith("2026-12-02T11:00:00")
    assert len(json.loads(calendar.read_text())) == 2
    written = run_cli(*arguments, "--write")
    assert written.returncode == 0, written.stderr
    assert json.loads((output / "plan.json").read_text())["calendar_saved"]
    assert len(json.loads(calendar.read_text())) == 3


def test_invalid_exam_date_is_a_useful_cli_error(tmp_path):
    result = run_cli("plan", "--date", "2027-01-01", "--output", str(tmp_path))
    assert result.returncode == 1
    assert "already" in result.stderr
    assert "Traceback" not in result.stderr
