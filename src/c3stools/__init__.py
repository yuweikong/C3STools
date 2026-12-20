"""C3STools — Offline-first, constraint-verified Copernicus C3S seasonal forecast toolkit."""

from __future__ import annotations

__version__ = "1.0.0"

from .catalog import Catalog, refresh_catalog, resolve_catalog_dir
from .downloader import (
    DownloadEngine,
    EXIT_FAILED,
    EXIT_FATAL,
    EXIT_INTERRUPTED,
    EXIT_LOCKED,
    EXIT_OK,
    EXIT_PENDING,
    SingleInstanceLock,
    StateStore,
    auth_source,
    redact,
)
from .planner import Plan, Task, build_plan, plan_from_spec
from .registry import (
    ALIASES,
    ALL_CENTRES,
    PRESETS,
    STREAMS,
    SYSTEM_ORDER,
    VAR_GROUPS,
    fmt_bytes,
    resolve_vars,
)
from .verify import VerifyResult, verify_artifact, verify_directory

__all__ = [
    "__version__",
    "ALIASES",
    "ALL_CENTRES",
    "Catalog",
    "DownloadEngine",
    "EXIT_FAILED",
    "EXIT_FATAL",
    "EXIT_INTERRUPTED",
    "EXIT_LOCKED",
    "EXIT_OK",
    "EXIT_PENDING",
    "PRESETS",
    "Plan",
    "STREAMS",
    "SYSTEM_ORDER",
    "SingleInstanceLock",
    "StateStore",
    "Task",
    "VAR_GROUPS",
    "VerifyResult",
    "auth_source",
    "build_plan",
    "fmt_bytes",
    "plan_from_spec",
    "redact",
    "refresh_catalog",
    "resolve_catalog_dir",
    "resolve_vars",
    "verify_artifact",
    "verify_directory",
]
