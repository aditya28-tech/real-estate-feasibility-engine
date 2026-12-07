"""STEP 11 – app logic behind the screens: setup tracker, verdict, deal score, live scoreboard (no browser needed)."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ui                                                    # noqa: E402
from engine.cashflow import run_model                        # noqa: E402
from engine.inputs import blank_project, check_inputs        # noqa: E402
from conftest import variant                                 # noqa: E402


def _state(p):
    r = run_model(p)
    return r, check_inputs(p, r["costs"])


def test_blank_template_shows_empty_state_and_zero_progress():
    p = blank_project()
    r, iss = _state(p)
    steps = ui.setup_progress(p, iss, r)
    assert sum(s["done"] for s in steps if s["required"]) == 0
    assert ui.verdict(p, r, iss)[0] == "empty" and ui.deal_score(r) == 0
    assert ui.scoreboard_values(r)["gdv"] == 0 and ui.scoreboard_values(r)["irr"] is None


def test_sample_is_fully_set_up_with_a_verdict(project):
    r, iss = _state(project)
    assert iss == [] and all(s["done"] for s in ui.setup_progress(project, iss, r))
    code, label, _ = ui.verdict(project, r, iss)
    assert code == "review" and label == "GO WITH REVIEW"           # equity multiple 1.47x is below the 2.0x target
    assert ui.deal_score(r) == 86                                   # 6 of 7 benchmarks beaten


def test_verdict_turns_no_go_when_irr_falls_below_hurdle():
    p = variant(lambda p: p.finance.benchmarks.update(developer_irr=1.5))
    r, iss = _state(p)
    assert ui.verdict(p, r, iss)[0] == "nogo"


def test_verdict_go_when_every_benchmark_is_beaten():
    p = variant(lambda p: p.finance.benchmarks.update(equity_multiple=1.0))
    r, iss = _state(p)
    assert ui.verdict(p, r, iss)[0] == "go" and ui.deal_score(r) == 100


def test_scoreboard_delta_colours():
    assert "up" in ui._delta_html(0.30, 0.25, "irr") and "+5.0 pts" in ui._delta_html(0.30, 0.25, "irr")
    assert "up" in ui._delta_html(30.0, 35.0, "peak")              # lower peak funding is good news
    assert "down" in ui._delta_html(-1.0, 2.0, "npv")
    assert ui._delta_html(1.0, None, "npv") == ""
