"""Shared uCsim runner for offline MS509 application tests."""

import os
import subprocess
import tempfile
from pathlib import Path


def simulate(memory, commands, ucsim=os.environ.get("MS509_UCSIM", "ucsim_51")):
    with tempfile.TemporaryDirectory() as tmp:
        binpath = Path(tmp) / "simulation.rom"
        hexpath = Path(tmp) / "simulation.ihx"
        binpath.write_bytes(memory)
        subprocess.run(
            ["objcopy", "-I", "binary", "-O", "ihex", binpath, hexpath], check=True
        )
        script = Path(tmp) / "commands.txt"
        script.write_text(commands + "\n")
        return subprocess.run(
            [ucsim, "-c", "-", hexpath],
            input=f'exec "{script}"\nquit\n',
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=15,
            check=True,
        ).stdout
