"""STEP 1 – input structure: the sample is valid, saving works, and the checks catch mistakes."""
import copy
from datetime import date

from engine.inputs import CRORE, load_project, save_project, to_dict, validate


def test_sample_project_has_no_input_errors(project):
    assert validate(project) == []


def test_sample_matches_excel_inputs(project):
    act = project.active_products()
    assert len(act) == 4
    assert sum(p.area_sqft for p in act) == 920_000
    assert sum(p.area_sqft * p.rate for p in act) / CRORE == 803.0
    assert abs(sum(p.area_sqft * p.construction_rate for p in act) / CRORE - 270.4) < 1e-9


def test_save_and_load_gives_identical_project(project, tmp_path):
    path = tmp_path / "p.json"
    save_project(project, str(path))
    assert to_dict(load_project(str(path))) == to_dict(project)


def _errors_after(project, change):
    p = copy.deepcopy(project)
    change(p)
    return " | ".join(validate(p))


def test_any_start_date_is_accepted_and_q1_is_its_calendar_quarter(project):
    from engine.timeline import build_timeline
    assert "start" not in _errors_after(project, lambda p: setattr(p.info, "start_date", date(2027, 7, 15))).lower()
    project.info.start_date = date(2027, 7, 15)                     # mid-quarter date
    tl = build_timeline(project)
    assert tl.start_dates[0] == date(2027, 7, 1) and tl.end_dates[0] == date(2027, 9, 30)   # Q1 = Jul–Sep 2027
    assert tl.end_dates[1] == date(2027, 12, 31) and tl.fy[2] == "FY 2027-28" and tl.fy[3] == "FY 2028-29"


def test_quarter_end_start_date_keeps_old_behaviour(project):
    from engine.timeline import build_timeline
    project.info.start_date = date(2027, 6, 30)
    assert build_timeline(project).end_dates[0] == date(2027, 6, 30)


def test_catches_missing_start_date(project):
    assert "start date" in _errors_after(project, lambda p: setattr(p.info, "start_date", None))


def test_catches_payment_plan_not_100_percent(project):
    assert "must be exactly 100%" in _errors_after(project, lambda p: setattr(p.plan("CLP – Apartment").milestones[2], "pct", 0.05))


def test_catches_link_to_product_below(project):
    assert "ABOVE" in _errors_after(project, lambda p: setattr(p.products[1].timing, "launch_link_product", "Studios"))


def test_catches_booking_lag_above_12(project):
    assert "booking lag" in _errors_after(project, lambda p: setattr(p.plan("CLP – Apartment").milestones[1], "value", 13))


def test_catches_bad_values_for_the_new_trigger_types(project):
    def set_(trigger, value, due=None):
        def change(p):
            m = p.plan("CLP – Villa").milestones[3]
            m.trigger, m.value, m.due_date = trigger, value, due
        return change
    assert "days after booking" in _errors_after(project, set_("Booking + days", 2000))
    assert "months after booking" in _errors_after(project, set_("Booking + months", 40))
    assert "quarter must be a whole number 1–40" in _errors_after(project, set_("Fixed quarter (Q no.)", 45))
    assert "whole number between -40 and 40" in _errors_after(project, set_("Launch + quarters", 2.5))
    assert "pick the due date" in _errors_after(project, set_("Fixed date", 0, None))
    assert _errors_after(project, set_("Fixed date", 0, "2029-03-15")) == ""
    assert _errors_after(project, set_("Construction end + quarters", -2)) == ""


def test_old_project_files_still_open(project):
    """Files saved by the first app version (multiplier scenarios, zone shares) open with the same meaning."""
    from engine.inputs import from_dict
    d = to_dict(project)
    for sc, mult in zip(d["scenarios"], (0.75, 1.0, 1.5)):
        sc.pop("sales_period_change"); sc["sales_period_mult"] = mult
    d["zones"] = [{"name": "Villa Development", "share": 0.35}]
    assert to_dict(from_dict(d)) == to_dict(project)


def test_catches_advance_instalments_too_big(project):
    assert "exceed the total advance" in _errors_after(project, lambda p: setattr(p.initial, "dd_amount", 50))


def test_catches_invalid_bar_combination(project):
    assert "No BAR %" in _errors_after(project, lambda p: setattr(p.bar, "land_use", "Industrial"))


def test_catches_no_active_product(project):
    def change(p):
        p.info.project_type = "Plotted"
    assert "No product is active" in _errors_after(project, change)


def test_catches_duplicate_product_names(project):
    assert "different name" in _errors_after(project, lambda p: setattr(p.products[2], "name", "Villas"))


def test_project_type_filters_products(project):
    expected = {"Villa": ["Villas"],
                "Apartments": ["Apartments – Towers A & B", "Studios", "High-street retail"],
                "Mixed Development": ["Villas", "Apartments – Towers A & B", "Studios", "High-street retail"]}
    for ptype, names in expected.items():
        p = copy.deepcopy(project)
        p.info.project_type = ptype
        assert [x.name for x in p.active_products()] == names


def test_blank_template_starts_at_zero():
    """Like the Excel FINAL template: every number 0, every text / date / dropdown empty, nothing crashes."""
    from engine.inputs import blank_project, is_blank
    from engine.cashflow import run_model
    p = blank_project()
    def walk(x, path=""):
        if isinstance(x, dict):
            for k, v in x.items(): yield from walk(v, f"{path}.{k}")
        elif isinstance(x, list):
            for i, v in enumerate(x): yield from walk(v, f"{path}[{i}]")
        else:
            yield path, x
    names = {"Best Case", "Base Case", "Worst Case", "Follow Collections", "Follow Construction"}
    for path, v in walk(to_dict(p)):
        if path.endswith(".name") or path.endswith(".key") or isinstance(v, bool) or v is None:
            continue
        assert v in (0, 0.0, "") or v in names, f"{path} = {v!r}"
    assert is_blank(p)
    r = run_model(p)
    assert r["cashflow"].pnl["revenue"] == 0 and r["cashflow"].metrics["developer_irr"] is None
    assert any("start date" in x for x in r["problems"]) and any("No product" in x for x in r["problems"])


def test_filling_the_blank_template_gives_the_sample_results():
    """Typing the sample's inputs into the blank template reproduces the sample exactly (structure is identical)."""
    from engine.inputs import blank_project, from_dict, sample_project
    from engine.cashflow import run_model
    filled = blank_project()
    s = to_dict(sample_project())
    d = to_dict(filled)
    d.update({k: s[k] for k in ("info", "land", "scenarios", "products", "plans", "bar", "aif", "initial", "catch_up_lag", "finance")})
    d["costs"] = s["costs"]
    a, b = run_model(from_dict(d)), run_model(sample_project())
    assert a["problems"] == [] and abs(a["cashflow"].metrics["developer_irr"] - b["cashflow"].metrics["developer_irr"]) < 1e-12
