from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import yaml

from .models import AppConfig


def load_config(path: str | None = None) -> AppConfig:
    config = AppConfig()
    candidate = Path(path) if path else Path("/opt/internet-monitor/config.yaml")
    if not candidate.exists():
        return config

    loaded = yaml.safe_load(candidate.read_text(encoding="utf-8")) or {}
    return replace(
        config,
        refresh_seconds=int(loaded.get("refresh_seconds", config.refresh_seconds)),
        evidence_seconds=int(loaded.get("evidence_seconds", config.evidence_seconds)),
        db_path=str(loaded.get("db_path", config.db_path)),
        log_path=str(loaded.get("log_path", config.log_path)),
        max_db_size_mb=int(loaded.get("max_db_size_mb", config.max_db_size_mb)),
        retain_days_on_rebuild=int(
            loaded.get("retain_days_on_rebuild", config.retain_days_on_rebuild)
        ),
        reverse_dns_ttl_seconds=int(
            loaded.get("reverse_dns_ttl_seconds", config.reverse_dns_ttl_seconds)
        ),
    )

