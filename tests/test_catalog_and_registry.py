"""Tests for registry parsing, variable resolution, and bundled catalog integrity."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from c3stools.catalog import Catalog, refresh_catalog
from c3stools.registry import (
    ALL_CENTRES,
    STREAMS,
    parse_centres,
    parse_int_ranges,
    parse_lead_hours,
    parse_systems,
    resolve_stream_tokens,
    resolve_vars,
)


class TestRegistryAndCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = Catalog(prefer_bundled=True)

    def test_bundled_catalog_integrity(self) -> None:
        results = self.catalog.verify_integrity()
        self.assertEqual(len(results), len(STREAMS))
        for stream, ok, detail in results:
            self.assertTrue(ok, f"{stream} failed integrity check: {detail}")

    def test_chronological_system_ordering(self) -> None:
        cmcc_sys = self.catalog.ordered_systems("monthly-single", "cmcc")
        self.assertEqual(cmcc_sys, ["3", "35", "4"])

        ecmwf_sys = self.catalog.ordered_systems("monthly-single", "ecmwf")
        self.assertEqual(ecmwf_sys, ["4", "5", "51"])

        ukmo_sys = self.catalog.ordered_systems("monthly-single", "ukmo")
        self.assertEqual(ukmo_sys[-1], "610")
        self.assertEqual(ukmo_sys[0], "12")

    def test_parse_helpers(self) -> None:
        self.assertEqual(parse_int_ranges("2020-2022,2025"), [2020, 2021, 2022, 2025])
        self.assertEqual(parse_lead_hours("24-72:24"), "24,48,72")
        self.assertEqual(parse_lead_hours("daily"), "daily")
        self.assertEqual(parse_lead_hours("all"), "all")
        self.assertEqual(parse_centres("all"), list(ALL_CENTRES))
        self.assertEqual(parse_centres("ecmwf,cmcc,ecmwf"), ["ecmwf", "cmcc"])

        g, pc = parse_systems("ecmwf:51,cmcc:4")
        self.assertIsNone(g)
        self.assertEqual(pc, {"ecmwf": {"51"}, "cmcc": {"4"}})

        g2, pc2 = parse_systems("51,cmcc:4")
        self.assertEqual(g2, {"51"})
        self.assertEqual(pc2, {"cmcc": {"4"}})

        with self.assertRaises(ValueError):
            parse_centres("nonexistent_centre")
        with self.assertRaises(ValueError):
            parse_int_ranges("2025-2020")

    def test_stream_resolution(self) -> None:
        self.assertEqual(
            resolve_stream_tokens("monthly"),
            ["monthly-single", "monthly-pressure", "monthly-ocean"],
        )
        self.assertEqual(resolve_stream_tokens("all"), list(STREAMS.keys()))
        self.assertEqual(resolve_stream_tokens(preset_name="monthly-ocean-core"), ["monthly-ocean"])

    def test_pressure_levels_expansion(self) -> None:
        expanded = resolve_vars("monthly-pressure", "z,t", levels=["500", "850"])
        self.assertEqual(
            [(v.var, v.level, v.alias) for v in expanded],
            [
                ("geopotential", "500", "z500"),
                ("geopotential", "850", "z850"),
                ("temperature", "500", "t500"),
                ("temperature", "850", "t850"),
            ],
        )

        explicit = resolve_vars("monthly-pressure", "z500,geopotential@200,850@u")
        self.assertEqual(
            [(v.var, v.level, v.alias) for v in explicit],
            [
                ("geopotential", "500", "z500"),
                ("geopotential", "200", "z200"),
                ("u_component_of_wind", "850", "u850"),
            ],
        )

        with self.assertRaises(ValueError):
            resolve_vars("monthly-pressure", "z,t")
        with self.assertRaises(ValueError):
            resolve_vars("monthly-single", "t2m@500")

    def test_local_catalog_refresh_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "refreshed"
            src_constraints = self.catalog.root / "constraints"
            out_file = refresh_catalog(out_dir=out_dir, from_dir=src_constraints, verbose=False)
            self.assertTrue(out_file.is_file())
            reloaded = Catalog(catalog_dir=out_dir)
            self.assertTrue(all(ok for _, ok, _ in reloaded.verify_integrity()))


if __name__ == "__main__":
    unittest.main()
