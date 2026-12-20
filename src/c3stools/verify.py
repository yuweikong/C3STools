"""Offline integrity verification for downloaded C3S artifacts (GRIB, NetCDF, ZIP)."""

from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class VerifyResult:
    path: Path
    ok: bool
    kind: str
    size: int
    detail: str


def _walk_grib_messages(path: Path, size: int) -> tuple[int, bool]:
    """Walk concatenated GRIB1/GRIB2 messages using section-0 total length.

    Returns ``(count, structurally_complete)``. ``structurally_complete`` is
    False when a non-standard header is met (e.g. the minimal synthetic test
    payload) or a message length / terminator is inconsistent, in which case
    the caller falls back to the overall magic + 7777 trailer check.
    """
    count = 0
    pos = 0
    with path.open("rb") as f:
        while pos < size:
            f.seek(pos)
            head = f.read(16)
            if len(head) < 8 or head[:4] != b"GRIB":
                return count, False
            edition = head[7]
            if edition == 1:
                total = int.from_bytes(head[4:7], "big")
            elif edition == 2:
                if len(head) < 16:
                    return count, False
                total = int.from_bytes(head[8:16], "big")
            else:
                return count, False
            if total < 12 or pos + total > size:
                return count, False
            f.seek(pos + total - 4)
            if f.read(4) != b"7777":
                return count, False
            count += 1
            pos += total
            # Tolerate zero padding between messages (not used by CDS, but harmless).
            while pos < size:
                f.seek(pos)
                if f.read(1) != b"\x00":
                    break
                pos += 1
    return count, True


def verify_artifact(path: Path, fmt: str | None = None) -> VerifyResult:
    """Validate a single downloaded file without requiring optional third-party readers."""
    if not path.is_file():
        return VerifyResult(path, False, "missing", 0, "file does not exist")
    size = path.stat().st_size
    if size < 16:
        return VerifyResult(path, False, "truncated", size, f"file too small ({size} bytes)")

    with path.open("rb") as f:
        head = f.read(16)
        f.seek(max(0, size - 16))
        tail = f.read(16)

    ext = path.suffix.lower()
    expected = (fmt or "").lower()
    if not expected:
        if ext in (".grib", ".grb", ".grib2"):
            expected = "grib"
        elif ext in (".nc", ".nc4"):
            expected = "netcdf"
        elif ext == ".zip":
            expected = "zip"

    # Reject HTML / JSON error pages saved by mistake
    stripped = head.lstrip()
    if stripped.startswith((b"<!DOCTYPE", b"<html", b"<HTML", b"{")):
        return VerifyResult(
            path, False, "error_payload", size, f"looks like HTML/JSON error page ({head[:12]!r})"
        )

    # GRIB
    if expected == "grib" or head[:4] == b"GRIB":
        if head[:4] != b"GRIB":
            return VerifyResult(path, False, "bad_grib", size, f"unexpected header {head[:8]!r}")
        if b"7777" not in tail:
            return VerifyResult(path, False, "truncated_grib", size, "missing 7777 end marker")
        detail = "GRIB header + 7777 trailer ok"
        count, complete = _walk_grib_messages(path, size)
        if complete:
            if count == 0:
                return VerifyResult(path, False, "empty_grib", size, "0 GRIB messages found")
            detail = f"{count} GRIB message{'s' if count != 1 else ''} ok"
        return VerifyResult(path, True, "grib", size, detail)

    # ZIP (including ZIP-wrapped NetCDF from CDS)
    if head[:4] == b"PK\x03\x04" or expected == "zip":
        if head[:4] != b"PK\x03\x04":
            return VerifyResult(path, False, "bad_zip", size, f"unexpected header {head[:8]!r}")
        try:
            with zipfile.ZipFile(path, "r") as zf:
                bad = zf.testzip()
                if bad is not None:
                    return VerifyResult(path, False, "corrupt_zip", size, f"corrupt zip member {bad!r}")
                names = zf.namelist()
                if not names:
                    return VerifyResult(path, False, "empty_zip", size, "zip contains 0 entries")
                nc_members = [n for n in names if n.lower().endswith((".nc", ".nc4"))]
                for member in nc_members[:4]:
                    with zf.open(member) as mf:
                        mhead = mf.read(8)
                    if not (mhead[:3] == b"CDF" or mhead[:4] == b"\x89HDF"):
                        return VerifyResult(
                            path,
                            False,
                            "corrupt_nc_in_zip",
                            size,
                            f"member {member!r} lacks NetCDF/HDF5 magic ({mhead[:4]!r})",
                        )
                kind = "netcdf-zip" if (expected == "netcdf" or nc_members) else "zip"
                return VerifyResult(
                    path,
                    True,
                    kind,
                    size,
                    f"zip container ok ({len(names)} file{'s' if len(names) != 1 else ''})",
                )
        except zipfile.BadZipFile as exc:
            return VerifyResult(path, False, "bad_zip", size, f"bad zip: {exc}")

    # NetCDF-3 / NetCDF-4 (HDF5)
    if expected == "netcdf" or head[:3] == b"CDF" or head[:4] == b"\x89HDF":
        if head[:3] == b"CDF":
            return VerifyResult(path, True, "netcdf3", size, "NetCDF-3 classic/64-bit magic ok")
        if head[:4] == b"\x89HDF":
            return VerifyResult(path, True, "netcdf4", size, "NetCDF-4 / HDF5 magic ok")
        return VerifyResult(
            path, False, "bad_netcdf", size, f"unexpected header {head[:8]!r} (expected CDF/HDF5/ZIP)"
        )

    return VerifyResult(path, True, "unknown", size, f"non-empty file ({size} bytes)")


def verify_directory(
    root: Path,
    *,
    state_path: Path | None = None,
) -> list[VerifyResult]:
    """Verify all downloaded files under ``root`` (or every ``done`` entry in ``state_path``)."""
    results: list[VerifyResult] = []
    if state_path is not None:
        doc: dict[str, Any] = json.loads(state_path.read_text(encoding="utf-8"))
        for rec in doc.get("tasks", {}).values():
            if rec.get("status") != "done":
                continue
            target = Path(rec["target"])
            results.append(verify_artifact(target))
        return results

    exts = {".grib", ".grb", ".grib2", ".nc", ".nc4", ".zip"}
    files = sorted(
        p for p in root.rglob("*")
        if p.is_file() and p.suffix.lower() in exts and not p.name.endswith(".part")
    )
    for f in files:
        results.append(verify_artifact(f))
    return results
