"""Tests for artifact verification, locking, redaction, job adoption, and backoff."""

from __future__ import annotations

import os
import tempfile
import unittest
import zipfile
from pathlib import Path

from c3stools.downloader import (
    DownloadEngine,
    EXIT_FATAL,
    EXIT_INTERRUPTED,
    EXIT_OK,
    EXIT_PENDING,
    SingleInstanceLock,
    StateStore,
    redact,
)
from c3stools.planner import Task
from c3stools.verify import verify_artifact, verify_directory


def _dummy_task(target: Path, task_id: str = "t0001", fmt: str = "grib") -> Task:
    return Task(
        task_id=task_id,
        key=f"monthly-single|ecmwf|51|monthly_mean|-|2m_temperature|202401|-|lm1-6|{fmt}",
        stream="monthly-single",
        dataset="seasonal-monthly-single-levels",
        centre="ecmwf",
        system="51",
        product="monthly_mean",
        year=2024,
        months=("01",),
        days=(),
        variables=("2m_temperature",),
        var_aliases=("t2m",),
        levels=(),
        leads=("1", "2", "3", "4", "5", "6"),
        fmt=fmt,
        target=target,
        request={"originating_centre": "ecmwf", "system": "51"},
        est_bytes=1024,
    )


class _FakeRemote:
    def __init__(self, job_id: str, statuses: list[str], payload: bytes, interrupt_on_poll: bool = False):
        self.request_id = job_id
        self._statuses = list(statuses)
        self._payload = payload
        self._interrupt = interrupt_on_poll
        self.reply: dict[str, str] = {}

    def update(self) -> None:
        if self._interrupt:
            self._interrupt = False
            raise KeyboardInterrupt()
        if len(self._statuses) > 1:
            st = self._statuses.pop(0)
        else:
            st = self._statuses[0]
        self.reply = {"status": st, "jobID": self.request_id}

    def download(self, path: str) -> None:
        Path(path).write_bytes(self._payload)


class _FakeInnerClient:
    def __init__(self, remotes: dict[str, _FakeRemote]):
        self._remotes = remotes
        self.adopted_ids: list[str] = []

    def get_remote(self, job_id: str) -> _FakeRemote:
        self.adopted_ids.append(job_id)
        return self._remotes[job_id]


class _FakeCDSClient:
    def __init__(self, factory):
        self._factory = factory
        self.remotes: dict[str, _FakeRemote] = {}
        self.client = _FakeInnerClient(self.remotes)
        self.retrieve_calls = 0

    def retrieve(self, dataset: str, request: dict) -> _FakeRemote:
        self.retrieve_calls += 1
        remote = self._factory(self.retrieve_calls, dataset, request)
        self.remotes[remote.request_id] = remote
        return remote


class TestVerifyAndDownloader(unittest.TestCase):
    def test_verify_all_artifact_types(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            grib_ok = root / "ok.grib"
            grib_ok.write_bytes(b"GRIB" + b"\x00" * 32 + b"7777")
            self.assertTrue(verify_artifact(grib_ok, "grib").ok)

            grib_bad = root / "trunc.grib"
            grib_bad.write_bytes(b"GRIB" + b"\x00" * 32)
            self.assertFalse(verify_artifact(grib_bad, "grib").ok)

            nc3_ok = root / "ok3.nc"
            nc3_ok.write_bytes(b"CDF\x01" + b"\x00" * 32)
            self.assertTrue(verify_artifact(nc3_ok, "netcdf").ok)

            nc4_ok = root / "ok4.nc"
            nc4_ok.write_bytes(b"\x89HDF\r\n\x1a\n" + b"\x00" * 32)
            self.assertTrue(verify_artifact(nc4_ok, "netcdf").ok)

            zip_ok = root / "ocean.zip"
            with zipfile.ZipFile(zip_ok, "w") as zf:
                zf.writestr("data.nc", b"\x89HDF\r\n\x1a\n" + b"\x00" * 32)
            vr_zip = verify_artifact(zip_ok, "netcdf")
            self.assertTrue(vr_zip.ok)
            self.assertEqual(vr_zip.kind, "netcdf-zip")

            zip_bad_nc = root / "bad_inner.zip"
            with zipfile.ZipFile(zip_bad_nc, "w") as zf:
                zf.writestr("data.nc", b"NOT_A_NETCDF_FILE")
            self.assertFalse(verify_artifact(zip_bad_nc, "netcdf").ok)

            html_err = root / "err.grib"
            html_err.write_bytes(b"<!DOCTYPE html><html>502 Bad Gateway</html>")
            self.assertFalse(verify_artifact(html_err, "grib").ok)

            all_res = verify_directory(root)
            self.assertEqual(len(all_res), 7)

    def test_lock_and_redaction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lock_path = Path(tmp) / "c3s.lock"
            l1 = SingleInstanceLock(lock_path)
            l2 = SingleInstanceLock(lock_path)
            self.assertTrue(l1.acquire())
            self.assertFalse(l2.acquire())
            l1.release()
            self.assertTrue(l2.acquire())
            l2.release()

        secret = "12345678-1234-1234-1234-123456789abc"
        self.assertNotIn(secret, redact(f"Authorization: Bearer tok123 key:{secret}"))
        os.environ["CDSAPI_KEY"] = "super-secret-token"
        try:
            self.assertNotIn("super-secret-token", redact("failed with super-secret-token"))
        finally:
            del os.environ["CDSAPI_KEY"]

    def test_engine_interrupt_then_adopt_and_reuse(self) -> None:
        grib_payload = b"GRIB" + b"\x00" * 48 + b"7777"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = StateStore(root / ".state")
            task = _dummy_task(root / "out.grib")

            # Run 1: submits job-1, then user hits Ctrl+C while polling
            remote1 = _FakeRemote("job-0001", ["running", "successful"], grib_payload, interrupt_on_poll=True)
            client = _FakeCDSClient(lambda n, ds, req: remote1)
            engine = DownloadEngine(
                state,
                poll_start=1,
                poll_max=1,
                inter_task_sleep=0,
                client=client,
                sleep_fn=lambda _: None,
                log_fn=lambda _: None,
            )
            rc1 = engine.run([task])
            self.assertEqual(rc1, EXIT_INTERRUPTED)
            self.assertEqual(client.retrieve_calls, 1)
            self.assertEqual(state.get(task.task_id)["status"], "interrupted")
            self.assertEqual(state.get(task.task_id)["job_id"], "job-0001")

            # Run 2: reloads state and ADOPTS job-0001 without submitting again
            state2 = StateStore(root / ".state")
            engine2 = DownloadEngine(
                state2,
                poll_start=1,
                poll_max=1,
                inter_task_sleep=0,
                client=client,
                sleep_fn=lambda _: None,
                log_fn=lambda _: None,
            )
            rc2 = engine2.run([task])
            self.assertEqual(rc2, EXIT_OK)
            self.assertEqual(client.retrieve_calls, 1)
            self.assertEqual(client.client.adopted_ids, ["job-0001"])
            self.assertTrue(task.target.is_file())
            self.assertEqual(state2.get(task.task_id)["status"], "done")

            # Run 3: pre-flight local file reuse (0 API calls)
            rc3 = engine2.run([task])
            self.assertEqual(rc3, EXIT_OK)
            self.assertEqual(client.retrieve_calls, 1)

    def test_engine_cooldown_fatal_and_limit(self) -> None:
        grib_payload = b"GRIB" + b"\x00" * 48 + b"7777"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 429 cooldown ladder then success
            sleeps: list[float] = []

            def factory_429(call_n: int, ds: str, req: dict) -> _FakeRemote:
                if call_n == 1:
                    raise RuntimeError("HTTP 429 Too Many Requests")
                return _FakeRemote("job-ok", ["successful"], grib_payload)

            state = StateStore(root / ".s1")
            eng = DownloadEngine(
                state,
                cooldown_mins=(1, 2),
                max_cooldown_strikes=3,
                inter_task_sleep=0,
                client=_FakeCDSClient(factory_429),
                sleep_fn=sleeps.append,
                log_fn=lambda _: None,
            )
            rc = eng.run([_dummy_task(root / "a.grib", "t1")])
            self.assertEqual(rc, EXIT_OK)
            self.assertIn(60, sleeps)
            self.assertEqual(state.data["cooldown_strikes"], 0)

            # 403 licence error -> immediate EXIT_FATAL
            def factory_403(call_n: int, ds: str, req: dict) -> _FakeRemote:
                raise RuntimeError("403 Forbidden: licence not accepted")

            state2 = StateStore(root / ".s2")
            eng2 = DownloadEngine(
                state2,
                inter_task_sleep=0,
                client=_FakeCDSClient(factory_403),
                sleep_fn=lambda _: None,
                log_fn=lambda _: None,
            )
            self.assertEqual(eng2.run([_dummy_task(root / "b.grib", "t2")]), EXIT_FATAL)

            # --limit stops cleanly with EXIT_PENDING
            state3 = StateStore(root / ".s3")
            eng3 = DownloadEngine(
                state3,
                inter_task_sleep=0,
                client=_FakeCDSClient(lambda n, ds, req: _FakeRemote(f"j{n}", ["successful"], grib_payload)),
                sleep_fn=lambda _: None,
                log_fn=lambda _: None,
            )
            rc_lim = eng3.run(
                [_dummy_task(root / "c1.grib", "t3"), _dummy_task(root / "c2.grib", "t4")],
                limit=1,
            )
            self.assertEqual(rc_lim, EXIT_PENDING)


if __name__ == "__main__":
    unittest.main()
