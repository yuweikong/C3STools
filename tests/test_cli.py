"""End-to-end offline CLI tests for `c3s`."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from c3stools.cli import main

REPO_ROOT = Path(__file__).resolve().parents[1]


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    buf_out, buf_err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
        rc = main(argv)
    return rc, buf_out.getvalue(), buf_err.getvalue()


class TestCLI(unittest.TestCase):
    def test_inspect_subcommands(self) -> None:
        for argv in (
            ["inspect", "streams"],
            ["inspect", "centres"],
            ["inspect", "presets"],
            ["inspect", "groups"],
            ["inspect", "vars", "monthly-single", "--centre", "ecmwf"],
            ["inspect", "coverage", "monthly-ocean", "--centre", "cmcc"],
        ):
            rc, out, err = _run_cli(argv)
            self.assertEqual(rc, 0, f"{argv} failed: {err}")
            self.assertTrue(len(out.strip()) > 0)

    def test_catalog_info_and_verify(self) -> None:
        rc, out, _ = _run_cli(["catalog", "info", "--bundled"])
        self.assertEqual(rc, 0)
        self.assertIn("c3s-seasonal-catalog/v2", out)

        rc2, out2, _ = _run_cli(["catalog", "verify", "--bundled"])
        self.assertEqual(rc2, 0)
        self.assertEqual(out2.count("[OK"), 7)

    def test_download_dry_run_and_dump_plan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dump = Path(tmp) / "plan.json"
            rc, out, err = _run_cli([
                "download",
                "--preset", "monthly-core-ensmean",
                "--centres", "ecmwf,cmcc",
                "--years", "2024",
                "--months", "1,7",
                "--out", tmp,
                "--dump-plan", str(dump),
                "--dry-run",
            ])
            self.assertEqual(rc, 0, err)
            self.assertIn("Tasks planned : 4", out)
            doc = json.loads(dump.read_text(encoding="utf-8"))
            self.assertEqual(doc["task_count"], 4)
            # In 2024, CMCC operational ensemble_mean is system 35 (SPS3.5); SPS4 (4) starts operational in 2025/2026
            self.assertEqual({t["system"] for t in doc["tasks"]}, {"51", "35"})

            # In 2026, CMCC operational ensemble_mean switches to system 4 (SPS4)
            dump2 = Path(tmp) / "plan_2026.json"
            rc2, _, err2 = _run_cli([
                "download",
                "--preset", "monthly-core-ensmean",
                "--centres", "ecmwf,cmcc",
                "--years", "2026",
                "--months", "1",
                "--out", tmp,
                "--dump-plan", str(dump2),
                "--dry-run",
            ])
            self.assertEqual(rc2, 0, err2)
            doc2 = json.loads(dump2.read_text(encoding="utf-8"))
            self.assertEqual({t["system"] for t in doc2["tasks"]}, {"51", "4"})

    def test_spec_cli_override_and_doc_and_verify(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            spec = REPO_ROOT / "examples" / "monthly_multimodel_core.json"
            rc, out, err = _run_cli([
                "download",
                "--spec", str(spec),
                "--centres", "ecmwf",
                "--years", "2024",
                "--months", "1",
                "--out", tmp,
                "--dry-run",
            ])
            self.assertEqual(rc, 0, err)
            self.assertIn("Tasks planned :", out)

            doc_out = Path(tmp) / "CATALOG.md"
            rc_doc, _, _ = _run_cli(["doc", "--bundled", "--out", str(doc_out)])
            self.assertEqual(rc_doc, 0)
            self.assertTrue(doc_out.is_file())

            f_ok = Path(tmp) / "sample.grib"
            f_ok.write_bytes(b"GRIB" + b"\x00" * 32 + b"7777")
            rc_ver, out_ver, _ = _run_cli(["verify", tmp, "-v"])
            self.assertEqual(rc_ver, 0)
            self.assertIn("1 ok, 0 failed", out_ver)


if __name__ == "__main__":
    unittest.main()
