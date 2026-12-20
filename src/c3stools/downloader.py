"""Hard-serial, resumable, queue-polite CDS download engine.

Design guarantees:
  * Strictly one active CDS request per machine (enforced via ``SingleInstanceLock``).
  * Pre-flight reuse: existing verified local files are skipped without API calls.
  * Job adoption: if a previous run was interrupted while a CDS job was queued
    or running, the next run re-attaches via ``client.client.get_remote(job_id)``
    instead of submitting a duplicate job.
  * Stepped cooldown backoff on HTTP 429 / CDS queue pressure; immediate stop
    on 401/403/policy errors to prevent account lockouts.
  * Zero secret leakage: tokens and ``.cdsapirc`` keys are redacted from all logs.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Sequence

from .planner import Task
from .registry import fmt_bytes
from .verify import verify_artifact

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_FATAL = 2
EXIT_LOCKED = 3
EXIT_PENDING = 4
EXIT_INTERRUPTED = 130

ADOPTABLE_STATUSES = frozenset({"submitted", "accepted", "running", "interrupted"})

_KEY_RE = re.compile(
    r"(?i)(Bearer\s+\S+|PRIVATE-TOKEN:\s*\S+|Authorization\s*:\s*\S+|(?:api[_-]?)?key\s*[:=]\s*\S+)"
)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _configured_secrets() -> list[str]:
    """Actual credential values (env or ~/.cdsapirc); read in memory only."""
    vals: list[str] = []
    for var in ("CDSAPI_KEY", "CDSAPI_TOKEN"):
        val = os.environ.get(var, "").strip()
        if len(val) >= 8:
            vals.append(val)
    rc = Path(os.environ.get("CDSAPI_RC", Path.home() / ".cdsapirc"))
    try:
        if rc.is_file():
            for line in rc.read_text(encoding="utf-8", errors="ignore").splitlines():
                s = line.strip()
                if s.lower().startswith("key") and ":" in s:
                    val = s.split(":", 1)[1].strip()
                    if len(val) >= 8 and val not in vals:
                        vals.append(val)
    except OSError:
        pass
    return vals


def redact(text: str) -> str:
    """Scrub CDS API keys and auth headers from log strings.

    Request/job UUIDs are *kept*: they are not credentials and are needed for
    job adoption (``state.json`` must retain ``job_id``).
    """
    s = _KEY_RE.sub("<REDACTED>", str(text))
    for val in _configured_secrets():
        s = s.replace(val, "<REDACTED>")
    return s


def auth_source() -> str:
    """Describe where CDS credentials will be loaded from without exposing secrets."""
    if os.environ.get("CDSAPI_KEY"):
        url = os.environ.get("CDSAPI_URL", "https://cds.climate.copernicus.eu/api")
        return f"env:CDSAPI_KEY ({url})"
    rc = Path(os.environ.get("CDSAPI_RC", Path.home() / ".cdsapirc"))
    if rc.is_file():
        return f"file:{rc}"
    return f"MISSING ({rc} not found and CDSAPI_KEY unset)"


def _sha256_file(path: Path, max_bytes: int = 256 * 1024 * 1024) -> str | None:
    """Stream SHA-256 for files up to ``max_bytes`` (avoids long hashing on multi-GB files)."""
    size = path.stat().st_size
    if size > max_bytes:
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


class SingleInstanceLock:
    """Non-blocking exclusive file lock ensuring only one downloader runs per state dir."""

    def __init__(self, path: Path):
        self.path = path
        self._fp: Any = None

    def acquire(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fp = self.path.open("a+b")
        try:
            if os.name == "nt":
                import msvcrt  # type: ignore

                fp.seek(0)
                if self.path.stat().st_size == 0:
                    fp.write(b"\0")
                    fp.flush()
                fp.seek(0)
                msvcrt.locking(fp.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl  # type: ignore

                fcntl.flock(fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            fp.seek(0)
            fp.truncate()
            fp.write(f"pid={os.getpid()} started={utc_now()}\n".encode("utf-8"))
            fp.flush()
            self._fp = fp
            return True
        except OSError:
            fp.close()
            return False

    def release(self) -> None:
        if self._fp is None:
            return
        try:
            if os.name == "nt":
                import msvcrt  # type: ignore

                self._fp.seek(0)
                msvcrt.locking(self._fp.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl  # type: ignore

                fcntl.flock(self._fp.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        try:
            self._fp.close()
        finally:
            self._fp = None

    def __enter__(self) -> "SingleInstanceLock":
        if not self.acquire():
            raise RuntimeError(f"lock already held: {self.path}")
        return self

    def __exit__(self, *_: Any) -> None:
        self.release()


class StateStore:
    """Atomic JSON task state + append-only JSONL audit trail."""

    def __init__(self, state_dir: Path):
        self.dir = state_dir
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "state.json"
        self.events = self.dir / "events.jsonl"
        self.data: dict[str, Any] = self._load()

    def _load(self) -> dict[str, Any]:
        if self.path.is_file():
            try:
                doc = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(doc, dict) and "tasks" in doc:
                    return doc
            except Exception:
                pass
        return {
            "schema": "c3stools-state/v1",
            "created_utc": utc_now(),
            "updated_utc": utc_now(),
            "cooldown_until": None,
            "cooldown_strikes": 0,
            "tasks": {},
        }

    def save(self) -> None:
        self.data["updated_utc"] = utc_now()
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        tmp.replace(self.path)

    def event(self, kind: str, **payload: Any) -> None:
        rec = {"ts": utc_now(), "event": kind}
        for k, v in payload.items():
            rec[k] = redact(v) if isinstance(v, str) else v
        with self.events.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def get(self, task_id: str) -> dict[str, Any]:
        return self.data["tasks"].get(task_id, {})

    def update(self, task_id: str, **fields: Any) -> dict[str, Any]:
        rec = self.data["tasks"].setdefault(task_id, {})
        for k, v in fields.items():
            if isinstance(v, Path):
                v = str(v)
            elif isinstance(v, str):
                v = redact(v)
            rec[k] = v
        rec["updated_utc"] = utc_now()
        return rec


class QueueRejected(Exception):
    """Transient CDS rate limit / queue saturation signal (HTTP 429 / 503)."""


class FatalAuthOrPolicy(Exception):
    """Non-retryable credential, licence, or account-policy error."""


_FATAL_PATTERNS = (
    "401",
    "403",
    "unauthorized",
    "forbidden",
    "invalid api key",
    "licence",
    "license",
    "terms of use",
    "cost limits",
    "account",
    "banned",
    "blocked",
)
_QUEUE_PATTERNS = (
    "429",
    "too many",
    "rate limit",
    "quota",
    "queue",
    "503",
    "502",
    "504",
    "temporarily unavailable",
)


def classify_error(exc: Exception) -> str:
    """Classify a CDS API exception as ``'fatal'``, ``'queue'``, or ``'transient'``."""
    msg = str(exc).lower()
    if any(p in msg for p in _FATAL_PATTERNS):
        return "fatal"
    if any(p in msg for p in _QUEUE_PATTERNS):
        return "queue"
    return "transient"


class DownloadEngine:
    """Strictly serial CDS downloader with adoption, verification, and backoff."""

    def __init__(
        self,
        state: StateStore,
        *,
        poll_start: int = 10,
        poll_max: int = 60,
        cooldown_mins: Sequence[int] = (30, 60, 180, 360),
        max_cooldown_strikes: int = 4,
        inter_task_sleep: float = 5.0,
        download_retries: int = 3,
        adopt: bool = True,
        client: Any = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        log_fn: Callable[[str], None] | None = None,
    ):
        self.state = state
        self.poll_start = max(1, int(poll_start))
        self.poll_max = max(self.poll_start, int(poll_max))
        self.cooldown_mins = tuple(int(x) for x in cooldown_mins) or (30, 60, 180, 360)
        self.max_cooldown_strikes = max(1, int(max_cooldown_strikes))
        self.inter_task_sleep = max(0.0, float(inter_task_sleep))
        self.download_retries = max(1, int(download_retries))
        self.adopt = bool(adopt)
        self._client = client
        self._sleep = sleep_fn
        self._log = log_fn or (lambda msg: print(f"[{utc_now()}] {redact(msg)}", flush=True))

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                import cdsapi  # type: ignore
            except ImportError as exc:
                raise FatalAuthOrPolicy(
                    "cdsapi is not installed; run `pip install cdsapi`"
                ) from exc
            self._client = cdsapi.Client(wait_until_complete=False, delete=False, quiet=True)
        return self._client

    def _remote_status(self, remote: Any) -> str:
        remote.update()
        reply = getattr(remote, "reply", None) or {}
        st = reply.get("status") or reply.get("state") or ""
        return str(st).lower()

    def _remote_job_id(self, remote: Any) -> str | None:
        rid = getattr(remote, "request_id", None)
        if rid:
            return str(rid)
        reply = getattr(remote, "reply", None) or {}
        for k in ("jobID", "request_id", "id"):
            if reply.get(k):
                return str(reply[k])
        return None

    def _remote_error(self, remote: Any) -> str:
        reply = getattr(remote, "reply", None) or {}
        err = reply.get("error") or reply.get("message") or reply
        return redact(str(err))

    def _attach_or_submit(self, task: Task, existing_job_id: str | None) -> tuple[Any, str | None]:
        client = self._get_client()

        if self.adopt and existing_job_id:
            try:
                inner = getattr(client, "client", None)
                if inner is not None and hasattr(inner, "get_remote"):
                    remote = inner.get_remote(existing_job_id)
                    st = self._remote_status(remote)
                    if st in ("accepted", "running", "successful", "completed", "queued"):
                        self._log(f"  adopted existing job {existing_job_id} (status={st})")
                        return remote, existing_job_id
                    self._log(f"  prior job {existing_job_id} ended with status={st}; resubmitting")
            except Exception as exc:
                self._log(f"  could not adopt job {existing_job_id} ({exc}); resubmitting")

        try:
            remote = client.retrieve(task.dataset, task.request)
        except Exception as exc:
            kind = classify_error(exc)
            if kind == "fatal":
                raise FatalAuthOrPolicy(str(exc)) from exc
            if kind == "queue":
                raise QueueRejected(str(exc)) from exc
            raise

        job_id = self._remote_job_id(remote)
        self.state.update(
            task.task_id,
            status="submitted",
            job_id=job_id,
            dataset=task.dataset,
            target=task.target,
            key=task.key,
            submitted_utc=utc_now(),
        )
        self.state.event("submitted", task_id=task.task_id, job_id=job_id, key=task.key)
        self.state.save()
        self._log(f"  submitted job_id={job_id}")
        return remote, job_id

    def _wait_remote(self, task: Task, remote: Any) -> None:
        delay = self.poll_start
        last_status = ""
        t0 = time.monotonic()
        while True:
            try:
                st = self._remote_status(remote)
            except Exception as exc:
                kind = classify_error(exc)
                if kind == "fatal":
                    raise FatalAuthOrPolicy(str(exc)) from exc
                if kind == "queue":
                    raise QueueRejected(str(exc)) from exc
                self._log(f"  poll error ({exc}); retrying in {delay}s")
                self._sleep(delay)
                delay = min(self.poll_max, int(delay * 1.5))
                continue

            if st != last_status:
                elapsed = int(time.monotonic() - t0)
                self._log(f"  status={st or 'unknown'} (elapsed={elapsed}s)")
                self.state.update(task.task_id, status=st or "running")
                self.state.save()
                last_status = st

            if st in ("successful", "completed"):
                return
            if st in ("failed", "rejected", "dismissed", "deleted"):
                err = self._remote_error(remote)
                kind = classify_error(RuntimeError(err))
                if kind == "fatal":
                    raise FatalAuthOrPolicy(err)
                if kind == "queue":
                    raise QueueRejected(err)
                raise RuntimeError(f"CDS job failed ({st}): {err}")

            self._sleep(delay)
            delay = min(self.poll_max, max(delay + 2, int(delay * 1.3)))

    def _download_and_verify(self, task: Task, remote: Any) -> tuple[int, str | None]:
        task.target.parent.mkdir(parents=True, exist_ok=True)
        part = task.target.with_name(task.target.name + ".part")
        last_err: Exception | None = None

        for attempt in range(1, self.download_retries + 1):
            try:
                if part.exists():
                    part.unlink()
                remote.download(str(part))
                vr = verify_artifact(part, fmt=task.fmt)
                if not vr.ok:
                    raise RuntimeError(f"artifact verification failed: {vr.detail}")
                part.replace(task.target)
                size = task.target.stat().st_size
                sha = _sha256_file(task.target)
                return size, sha
            except Exception as exc:
                last_err = exc
                self._log(f"  download attempt {attempt}/{self.download_retries} failed: {exc}")
                if attempt < self.download_retries:
                    self._sleep(min(60, 5 * attempt))
        raise RuntimeError(f"download failed after {self.download_retries} attempts: {last_err}")

    def _handle_cooldown(self, reason: str, task: Task) -> bool:
        strikes = int(self.state.data.get("cooldown_strikes", 0)) + 1
        self.state.data["cooldown_strikes"] = strikes
        idx = min(strikes - 1, len(self.cooldown_mins) - 1)
        mins = self.cooldown_mins[idx]
        until_ts = time.time() + mins * 60
        until_iso = datetime.fromtimestamp(until_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.state.data["cooldown_until"] = until_iso
        self.state.update(task.task_id, status="cooldown", last_error=reason)
        self.state.event(
            "cooldown",
            task_id=task.task_id,
            strikes=strikes,
            wait_min=mins,
            until=until_iso,
            reason=reason,
        )
        self.state.save()

        if strikes >= self.max_cooldown_strikes:
            self._log(
                f"ABORT: hit {strikes}/{self.max_cooldown_strikes} consecutive cooldown strikes "
                f"(last reason: {reason}). Stopping to protect CDS account."
            )
            return False

        self._log(
            f"COOLDOWN strike {strikes}/{self.max_cooldown_strikes}: sleeping {mins} min "
            f"(until {until_iso}) due to: {reason}"
        )
        self._sleep(mins * 60)
        return True

    def run(self, tasks: Sequence[Task], *, limit: int | None = None) -> int:
        """Execute ``tasks`` serially. Returns one of the ``EXIT_*`` status codes."""
        total = len(tasks)
        done_count = 0
        skipped_existing = 0
        failed_count = 0
        executed = 0

        for idx, task in enumerate(tasks, 1):
            if limit is not None and executed >= limit:
                self._log(f"Reached --limit {limit}; stopping cleanly ({total - idx + 1} tasks remain).")
                return EXIT_PENDING

            if task.target.is_file():
                vr = verify_artifact(task.target, fmt=task.fmt)
                if vr.ok:
                    skipped_existing += 1
                    rec = self.state.get(task.task_id)
                    if rec.get("status") != "done":
                        self.state.update(
                            task.task_id,
                            status="done",
                            target=task.target,
                            key=task.key,
                            size_bytes=vr.size,
                            verified_detail=vr.detail,
                        )
                        self.state.save()
                    continue
                self._log(f"[{idx}/{total}] existing file invalid ({vr.detail}); re-downloading {task.target.name}")
                task.target.unlink(missing_ok=True)

            self._log(
                f"[{idx}/{total}] {task.stream} | {task.centre}/sys{task.system} | {task.product} | "
                f"{','.join(task.var_aliases)} | {task.year}-{','.join(task.months)} "
                f"(est {fmt_bytes(task.est_bytes)})"
            )
            executed += 1

            while True:
                rec = self.state.get(task.task_id)
                existing_job = (
                    rec.get("job_id")
                    if rec.get("status") in ADOPTABLE_STATUSES
                    else None
                )
                try:
                    remote, job_id = self._attach_or_submit(task, existing_job)
                    self._wait_remote(task, remote)
                    size, sha = self._download_and_verify(task, remote)
                    self.state.data["cooldown_strikes"] = 0
                    self.state.data["cooldown_until"] = None
                    self.state.update(
                        task.task_id,
                        status="done",
                        job_id=job_id,
                        target=task.target,
                        key=task.key,
                        size_bytes=size,
                        sha256=sha,
                        completed_utc=utc_now(),
                    )
                    self.state.event(
                        "done", task_id=task.task_id, job_id=job_id, size_bytes=size, target=str(task.target)
                    )
                    self.state.save()
                    done_count += 1
                    self._log(f"  DONE -> {task.target} ({fmt_bytes(size)})")
                    if self.inter_task_sleep > 0 and idx < total:
                        self._sleep(self.inter_task_sleep)
                    break

                except FatalAuthOrPolicy as exc:
                    self._log(f"FATAL (auth/policy): {exc}")
                    self.state.update(task.task_id, status="fatal", last_error=str(exc))
                    self.state.event("fatal", task_id=task.task_id, error=str(exc))
                    self.state.save()
                    return EXIT_FATAL

                except QueueRejected as exc:
                    if not self._handle_cooldown(str(exc), task):
                        return EXIT_FATAL

                except KeyboardInterrupt:
                    self._log("Interrupted by user (state & job_id preserved for adoption on next run).")
                    self.state.update(task.task_id, status="interrupted")
                    self.state.event("interrupted", task_id=task.task_id)
                    self.state.save()
                    return EXIT_INTERRUPTED

                except Exception as exc:
                    failed_count += 1
                    self._log(f"  FAILED: {exc}")
                    self.state.update(task.task_id, status="failed", last_error=str(exc))
                    self.state.event("failed", task_id=task.task_id, error=str(exc))
                    self.state.save()
                    break

        self._log(
            f"Summary: total={total}, newly_downloaded={done_count}, "
            f"skipped_existing={skipped_existing}, failed={failed_count}"
        )
        return EXIT_OK if failed_count == 0 else EXIT_FAILED
