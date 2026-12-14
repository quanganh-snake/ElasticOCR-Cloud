"""Optional live gate for the parameterized JMeter workload and OCR assertions."""

import csv
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]


@pytest.mark.lab
def test_jmeter_plan_uploads_real_fixture_and_checks_ocr(tmp_path: Path) -> None:
    endpoint = os.getenv("ELASTICOCR_LAB_HOST")
    jmeter = os.getenv("ELASTICOCR_LAB_JMETER") or shutil.which("jmeter")
    if not endpoint or not jmeter:
        pytest.skip("Set ELASTICOCR_LAB_HOST and an installed JMeter binary")
    fixture = ROOT / "tests/fixtures/elasticocr-vie-eng.png"
    jtl = tmp_path / "plan-smoke.jtl"
    command = [
        jmeter,
        "-n",
        "-t",
        str(ROOT / "load-testing/elasticocr.jmx"),
        f"-Jhost={endpoint}",
        f"-Jport={os.getenv('ELASTICOCR_LAB_PORT', '8080')}",
        f"-Jimage={fixture}",
        "-Jthreads=1",
        "-Jramp=1",
        "-Jduration=5",
        "-Jjmeter.save.saveservice.output_format=csv",
        "-Jjmeter.save.saveservice.timestamp_format=ms",
        "-l",
        str(jtl),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=45, check=False)  # noqa: S603 - operator-configured lab executable
    assert completed.returncode == 0, completed.stderr[-1000:]
    with jtl.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert rows
    assert all(row["responseCode"] == "200" and row["success"].lower() == "true" for row in rows)
