"""Tests for offline C3S task planning, system policies, bundling, and specs."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from c3stools.catalog import Catalog
from c3stools.planner import build_plan, plan_from_spec

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestPlanner(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = Catalog(prefer_bundled=True)

    def test_consistent_policy_picks_cmcc_sys4_and_ecmwf_sys51(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plan = build_plan(
                self.catalog,
                streams=["monthly-single"],
                centres=["ecmwf", "cmcc"],
                years=[2021, 2022, 2023, 2024],
                months=[1, 6, 12],
                vars_text="t2m,sst",
                products=["monthly_mean"],
                system_policy="consistent",
                out_dir=Path(tmp),
            )
            self.assertEqual(plan.selected_systems[("monthly-single", "ecmwf", "monthly_mean")], ["51"])
            self.assertEqual(plan.selected_systems[("monthly-single", "cmcc", "monthly_mean")], ["4"])
            self.assertEqual(len(plan.tasks), 2 * 4 * 3)

    def test_per_centre_systems_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plan = build_plan(
                self.catalog,
                streams=["monthly-single"],
                centres=["ecmwf", "cmcc"],
                years=[2023, 2024],
                months=[1],
                vars_text="t2m",
                products=["monthly_mean"],
                systems="ecmwf:51,cmcc:35",
                out_dir=Path(tmp),
            )
            self.assertEqual(plan.selected_systems[("monthly-single", "ecmwf", "monthly_mean")], ["51"])
            self.assertEqual(plan.selected_systems[("monthly-single", "cmcc", "monthly_mean")], ["35"])

    def test_ukmo_multiyear_emits_fallback_note(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plan = build_plan(
                self.catalog,
                streams=["monthly-single"],
                centres=["ukmo"],
                years=[2023, 2024, 2025],
                months=[1, 6],
                vars_text="t2m",
                products=["monthly_mean"],
                system_policy="consistent",
                out_dir=Path(tmp),
            )
            self.assertGreater(len(plan.tasks), 0)
            self.assertTrue(any("ukmo" in n and "falling back" in n for n in plan.notes))

    def test_monthly_ocean_auto_hindcast_forecast_and_format(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plan = build_plan(
                self.catalog,
                streams=["monthly-ocean"],
                centres=["ecmwf"],
                years=[2015, 2024],
                months=[1],
                vars_text="mld,sit",
                fmt="grib",  # should auto-switch to netcdf with note
                out_dir=Path(tmp),
            )
            self.assertEqual(len(plan.tasks), 2)
            by_year = {t.year: t for t in plan.tasks}
            self.assertEqual(by_year[2015].product, "hindcast")
            self.assertEqual(by_year[2024].product, "forecast")
            self.assertTrue(all(t.fmt == "netcdf" and t.target.suffix == ".zip" for t in plan.tasks))
            self.assertTrue(any("switched to 'netcdf'" in n for n in plan.notes))

    def test_bundle_year_period_tags_and_byte_scaling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plan_m = build_plan(
                self.catalog,
                streams=["monthly-single"],
                centres=["ecmwf"],
                years=[2024],
                months=[1, 2, 3, 4, 5, 6],
                vars_text="t2m,msl",
                products=["ensemble_mean"],
                bundle="month",
                out_dir=Path(tmp),
            )
            plan_y = build_plan(
                self.catalog,
                streams=["monthly-single"],
                centres=["ecmwf"],
                years=[2024],
                months=[1, 2, 3, 4, 5, 6],
                vars_text="t2m,msl",
                products=["ensemble_mean"],
                bundle="year",
                out_dir=Path(tmp),
            )
            self.assertEqual(len(plan_m.tasks), 6)
            self.assertEqual(len(plan_y.tasks), 1)
            self.assertEqual(plan_m.total_est_bytes, plan_y.total_est_bytes)
            self.assertIn("2024m01-06", plan_y.tasks[0].target.name)

    def test_daily_init_days_filename_distinct_and_static_lsm(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p1 = build_plan(
                self.catalog,
                streams=["daily-single"],
                centres=["ecmwf"],
                years=[2024],
                months=[5],
                vars_text="t2m",
                lead_hours="24-48:24",
                init_days="1",
                out_dir=Path(tmp),
            )
            p2 = build_plan(
                self.catalog,
                streams=["daily-single"],
                centres=["ecmwf"],
                years=[2024],
                months=[5],
                vars_text="lsm,orog",
                lead_hours="daily",
                init_days="auto",
                out_dir=Path(tmp),
            )
            self.assertEqual(len(p1.tasks), 1)
            self.assertIn("_d01_", p1.tasks[0].target.name)

            # Static fields must survive lead_hours="daily" at leadtime_hour=0
            self.assertEqual(len(p2.tasks), 1)
            self.assertEqual(p2.tasks[0].leads, ("0",))
            self.assertEqual(p2.tasks[0].request["leadtime_hour"], ["0"])

            # Layout switch
            p_stream = build_plan(
                self.catalog,
                streams=["monthly-single"],
                centres=["ecmwf"],
                years=[2024],
                months=[1],
                vars_text="t2m",
                layout="stream",
                out_dir=Path(tmp),
            )
            rel = p_stream.tasks[0].target.relative_to(Path(tmp))
            self.assertEqual(rel.parts[0], "monthly_single_levels")

    def test_example_specs_plan_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("monthly_multimodel_core.json", "daily_polar_seaice.json"):
                spec_path = REPO_ROOT / "examples" / name
                plan = plan_from_spec(
                    self.catalog,
                    spec_path,
                    out_dir=Path(tmp),
                    overrides={"years": "2024", "months": "5"},
                )
                self.assertGreater(len(plan.tasks), 0, f"{name} produced 0 tasks")
                self.assertEqual(len(plan.tasks), len({t.task_id for t in plan.tasks}))


if __name__ == "__main__":
    unittest.main()
