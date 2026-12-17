import subprocess
import sys
from pathlib import Path

from gestalt.palettes import diverging

SCRIPT = Path(__file__).parents[1] / "scripts" / "derive_dark_diverging.py"


def test_the_script_reproduces_the_stored_dark_diverging_stops() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT)], capture_output=True, text=True, check=True, timeout=60
    )

    assert tuple(result.stdout.split()) == diverging(dark=True).colors
