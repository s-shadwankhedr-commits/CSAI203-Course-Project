"""Bonus 1C: controllers reach the database only through repositories/services."""
import pathlib
import re

import pytest

CONTROLLERS = sorted(pathlib.Path(__file__).resolve().parents[2].glob("src/controllers/*_controller.py"))


FORBIDDEN = [r"db\.session", r"\.query\b", r"src\.extensions", r"sqlalchemy", r"from src\.models"]


@pytest.mark.parametrize("path", CONTROLLERS, ids=lambda p: p.name)
def test_controllers_never_touch_storage_directly(path):
    """Bonus 1C: controllers talk to repositories/services only."""
    source = path.read_text()
    for pattern in FORBIDDEN:
        lines = [l for l in source.splitlines() if re.search(pattern, l)]
        # group_controller may import the SQLAlchemyError type to report a failed save
        lines = [l for l in lines if "import SQLAlchemyError" not in l]
        assert not lines, f"{path.name} uses storage directly: {lines}"
