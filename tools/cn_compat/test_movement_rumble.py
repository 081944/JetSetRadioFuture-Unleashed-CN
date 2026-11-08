"""Run movement feedback event-sequence tests against the actual C module."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix="jsrf-movement-rumble-") as folder:
    exe = Path(folder) / "movement_rumble.exe"
    subprocess.run([
        "gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
        "-I", str(ROOT / "port"),
        str(ROOT / "tools/cn_compat/test_movement_rumble.c"),
        str(ROOT / "port/android/movement_rumble.c"), "-lm", "-o", str(exe),
    ], check=True)
    subprocess.run([str(exe)], check=True)
