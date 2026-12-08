import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
NEEDLE2 = os.path.join(ROOT, "assets", "needle2", "needle2.cact")
BUILD = os.environ.get("MAJOR_BUILD") or os.path.join(ROOT, "build", "host")      # the website runs build/host


@pytest.fixture(scope="session")
def engine():
    """Path to the host engine CLI (built on demand)."""
    exe = os.path.join(BUILD, "nd_dump")
    cmake = shutil.which("cmake") or os.path.join(os.path.dirname(sys.executable), "cmake")
    subprocess.run([cmake, "-S", os.path.join(ROOT, "host"), "-B", BUILD,
                    "-DCMAKE_BUILD_TYPE=Release"], check=True, capture_output=True)
    subprocess.run([cmake, "--build", BUILD, "-j4"], check=True, capture_output=True)
    return exe


@pytest.fixture(scope="session")
def needle2():
    if not os.path.exists(NEEDLE2):
        pytest.skip("assets/needle2/needle2.cact not downloaded")
    return NEEDLE2
