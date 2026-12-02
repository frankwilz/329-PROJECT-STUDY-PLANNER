import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest


@pytest.fixture
def profile():
    return json.loads((Path(__file__).resolve().parents[1] / "examples/balanced.json").read_text())


@pytest.fixture
def now():
    return datetime(2026, 12, 2, 9, tzinfo=ZoneInfo("America/Vancouver"))
