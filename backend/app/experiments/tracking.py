import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from typing import Any
import pandas as pd
import yaml


def get_git_commit_hash() -> str:
    """Retrieve current git commit hash, or return 'UNKNOWN' if git is not available."""
    try:
        res = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
            timeout=3,
        )
        if res.returncode == 0:
            return res.stdout.strip()
    except Exception:
        pass
    return "UNKNOWN"


def get_library_versions() -> dict[str, str]:
    """Capture pinned library versions for Scientific Rule 12 reproducibility."""
    versions: dict[str, str] = {
        "python": platform.python_version(),
    }

    modules = [
        "pandas",
        "numpy",
        "scipy",
        "sklearn",
        "rapidfuzz",
        "sqlalchemy",
        "pydantic",
        "alembic",
        "fastapi",
    ]

    for mod_name in modules:
        try:
            mod = __import__(mod_name)
            versions[mod_name] = getattr(mod, "__version__", "installed")
        except ImportError:
            versions[mod_name] = "not_installed"

    return versions


def compute_config_hash(config_content: str | bytes | dict[str, Any]) -> str:
    """Calculate SHA-256 digest of experiment configuration."""
    hasher = hashlib.sha256()
    if isinstance(config_content, dict):
        canonical_str = json.dumps(config_content, sort_keys=True, default=str)
        hasher.update(canonical_str.encode("utf-8"))
    elif isinstance(config_content, str):
        hasher.update(config_content.encode("utf-8"))
    else:
        hasher.update(config_content)
    return hasher.hexdigest()


def get_default_results_dir() -> Path:
    """Resolve research/results directory regardless of whether invoked from repo root or backend."""
    current = Path.cwd()
    if (current / "research").exists():
        return (current / "research" / "results").resolve()
    if (current.parent / "research").exists():
        return (current.parent / "research" / "results").resolve()
    return (current / "research" / "results").resolve()


class ExperimentTracker:
    """
    Manages reproducible experiment metadata, timings, configuration digests,
    and output persistence (Scientific Rule 12 & EXPERIMENT_PROTOCOL.md Section 6).
    """

    def __init__(
        self,
        run_id: str | None = None,
        results_dir: Path | str | None = None,
    ) -> None:
        timestamp_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")
        self.run_id = run_id or f"run_{timestamp_str}_{os.urandom(3).hex()}"

        base_results = (
            Path(results_dir).resolve()
            if results_dir
            else get_default_results_dir()
        )
        self.run_dir = base_results / self.run_id
        self.run_dir.mkdir(parents=True, exist_ok=True)

        self.start_time: datetime.datetime | None = None
        self.end_time: datetime.datetime | None = None
        self.config_hash: str = ""
        self.seed: int = 42
        self.git_commit: str = "UNKNOWN"
        self.library_versions: dict[str, str] = {}
        self.metrics: dict[str, Any] = {}
        self.artifacts: list[str] = []

    def start_run(
        self,
        config: dict[str, Any] | None = None,
        config_path: Path | str | None = None,
        seed: int = 42,
    ) -> None:
        """Mark experiment run beginning and record provenance metadata."""
        self.start_time = datetime.datetime.now(datetime.timezone.utc)
        self.seed = seed
        self.git_commit = get_git_commit_hash()
        self.library_versions = get_library_versions()

        raw_config: dict[str, Any] = {}
        if config_path and Path(config_path).exists():
            content = Path(config_path).read_text(encoding="utf-8")
            self.config_hash = compute_config_hash(content)
            try:
                raw_config = yaml.safe_load(content) or {}
            except Exception:
                raw_config = {"raw_content": content}
            # Save copy of source config
            (self.run_dir / "config.yaml").write_text(content, encoding="utf-8")
        elif config is not None:
            raw_config = config
            self.config_hash = compute_config_hash(config)
            (self.run_dir / "config.json").write_text(
                json.dumps(config, indent=2, default=str), encoding="utf-8"
            )
        else:
            self.config_hash = compute_config_hash({"seed": seed})

    def log_metrics(self, metrics: dict[str, Any]) -> None:
        """Log evaluated metric values."""
        self.metrics.update(metrics)

    def save_artifact(self, name: str, data: pd.DataFrame | dict[str, Any] | str) -> Path:
        """Persist intermediate or final experiment artifact into the run directory."""
        target_path = self.run_dir / name
        target_path.parent.mkdir(parents=True, exist_ok=True)

        if isinstance(data, pd.DataFrame):
            data.to_csv(target_path, index=False)
        elif isinstance(data, dict):
            target_path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        else:
            target_path.write_text(str(data), encoding="utf-8")

        self.artifacts.append(name)
        return target_path

    def finish_run(self, status: str = "COMPLETED") -> dict[str, Any]:
        """Finalize experiment run, compute wall-clock timings, and write manifest.json."""
        self.end_time = datetime.datetime.now(datetime.timezone.utc)
        duration_s = (
            (self.end_time - self.start_time).total_seconds()
            if self.start_time
            else 0.0
        )

        manifest: dict[str, Any] = {
            "run_id": self.run_id,
            "status": status,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": round(duration_s, 4),
            "config_hash": self.config_hash,
            "seed": self.seed,
            "git_commit": self.git_commit,
            "system_info": {
                "os": platform.system(),
                "os_release": platform.release(),
                "machine": platform.machine(),
                "python_executable": sys.executable,
            },
            "library_versions": self.library_versions,
            "metrics": self.metrics,
            "artifacts": self.artifacts,
        }

        manifest_path = self.run_dir / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
        return manifest
