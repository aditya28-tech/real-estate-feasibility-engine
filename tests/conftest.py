"""Shared set-up for all tests: makes the 'engine' package importable and provides ready-made results."""
import copy, os, sys

import pytest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the feasibility_app folder
sys.path.insert(0, BASE)

from engine.inputs import sample_project          # noqa: E402
from engine.cashflow import run_model             # noqa: E402

EXCEL_PATH = os.path.join(BASE, "data", "Feasibility_Engine_Sample.xlsx")        # the Excel model filled with the sample
TEMPLATE_PATH = os.path.join(BASE, "data", "Feasibility_Engine_FINAL.xlsx")      # the blank Excel template (all inputs 0)
TRIGGER_CHECK_PATH = os.path.join(BASE, "data", "Excel_CLP_Trigger_Check.xlsx")  # sample + a villa plan using the new triggers


@pytest.fixture
def project():
    """A fresh copy of the sample project for every test (tests can change it freely)."""
    return sample_project()


@pytest.fixture(scope="session")
def base():
    """The full model results for the sample project (calculated once)."""
    return run_model(sample_project())


def variant(change):
    """Sample project with one change applied, e.g. variant(lambda p: setattr(p.info, 'scenario', 'Worst Case'))."""
    p = sample_project()
    change(p)
    return p
FUNDING_CHECK_PATH = os.path.join(BASE, "data", "Excel_Funding_Check.xlsx")   # sample + 70% escrow + ₹60 Cr loan
