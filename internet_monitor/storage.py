from __future__ import annotations

import csv
import json
import os
import sqlite3
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from .models import EvidenceEvent, InterfaceSample


class DatabaseManager:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)

    def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS service_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    ended_at TEXT,
                    version TEXT,
                    hostname TEXT
                );
                CREATE TABLE IF NOT EXISTS interface_samples (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sampled_at TEXT NOT NULL,
                    interface TEXT NOT NULL,
                    is_up INTEGER NOT NULL,
                    ipv4 TEXT,
                    ipv6 TEXT,
                    rx_bytes INTEGER NOT NULL,
                    tx_bytes INTEGER NOT NULL,
                    rx_rate_bps REAL NOT NULL,
                    tx_rate_bps REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_interface_samples_window
                ON interface_samples(interface, sampled_at);
                CREATE TABLE IF NOT EXISTS evidence_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    observed_at TEXT NOT NULL,
                    interface TEXT NOT NULL,
                    protocol TEXT NOT NULL,
                    local_ip TEXT NOT NULL,
                    local_port INTEGER NOT NULL,
                    remote_ip TEXT NOT NULL,
                    remote_port INTEGER NOT NULL,
                    domain TEXT NOT NULL,
                    source TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_evidence_events_window
                ON evidence_events(interface, observed_at);
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def insert_interface_samples(self, samples: list[InterfaceSample]) -> None:
        if not samples:
            return
        with self.connect() as connection:
            connection.executemany(
                """
                INSERT INTO interface_samples
                    (sampled_at, interface, is_up, ipv4, ipv6, rx_bytes, tx_bytes, rx_rate_bps, tx_rate_bps)
                VALUES
                    (:sampled_at, :interface, :is_up, :ipv4, :ipv6, :rx_bytes, :tx_bytes, :rx_rate_bps, :tx_rate_bps)
                """,
                [
                    {
                        **asdict(sample),
                        "sampled_at": sample.sampled_at.isoformat(),
                        "is_up": int(sample.is_up),
                    }
                    for sample in samples
                ],
            )

    def insert_evidence_events(self, events: list[EvidenceEvent]) -> None:
        if not events:
            return
        with self.connect() as connection:
            connection.executemany(
                """
                INSERT INTO evidence_events
                    (observed_at, interface, protocol, local_ip, local_port, remote_ip, remote_port, domain, source)
                VALUES
                    (:observed_at, :interface, :protocol, :local_ip, :local_port, :remote_ip, :remote_port, :domain, :source)
                """,
                [
                    {**asdict(event), "observed_at": event.observed_at.isoformat()}
                    for event in events
                ],
            )

    def fetch_usage_window(
        self,
        start: datetime,
        end: datetime,
        interface: str | None,
    ) -> list[InterfaceSample]:
        query = """
            SELECT sampled_at, interface, is_up, ipv4, ipv6, rx_bytes, tx_bytes, rx_rate_bps, tx_rate_bps
            FROM interface_samples
            WHERE sampled_at >= ? AND sampled_at <= ?
        """
        params: list[object] = [start.isoformat(), end.isoformat()]
        if interface:
            query += " AND interface = ?"
            params.append(interface)
        query += " ORDER BY interface, sampled_at"

        with self.connect() as connection:
            rows = connection.execute(query, params).fetchall()

        return [
            InterfaceSample(
                sampled_at=datetime.fromisoformat(row["sampled_at"]),
                interface=row["interface"],
                is_up=bool(row["is_up"]),
                ipv4=row["ipv4"],
                ipv6=row["ipv6"],
                rx_bytes=row["rx_bytes"],
                tx_bytes=row["tx_bytes"],
                rx_rate_bps=row["rx_rate_bps"],
                tx_rate_bps=row["tx_rate_bps"],
            )
            for row in rows
        ]

    def fetch_evidence_window(
        self,
        start: datetime,
        end: datetime,
        interface: str | None,
    ) -> list[EvidenceEvent]:
        query = """
            SELECT observed_at, interface, protocol, local_ip, local_port, remote_ip, remote_port, domain, source
            FROM evidence_events
            WHERE observed_at >= ? AND observed_at <= ?
        """
        params: list[object] = [start.isoformat(), end.isoformat()]
        if interface:
            query += " AND interface = ?"
            params.append(interface)
        query += " ORDER BY observed_at DESC"

        with self.connect() as connection:
            rows = connection.execute(query, params).fetchall()

        return [
            EvidenceEvent(
                observed_at=datetime.fromisoformat(row["observed_at"]),
                interface=row["interface"],
                protocol=row["protocol"],
                local_ip=row["local_ip"],
                local_port=row["local_port"],
                remote_ip=row["remote_ip"],
                remote_port=row["remote_port"],
                domain=row["domain"],
                source=row["source"],
            )
            for row in rows
        ]

    def reset_database(self) -> None:
        if self.db_path.exists():
            self.db_path.unlink()
        self.initialize()

    def rebuild_database(self, keep_since: datetime) -> None:
        temp_path = self.db_path.with_suffix(".tmp")
        temp_manager = DatabaseManager(temp_path)
        temp_manager.initialize()

        usage_rows = self.fetch_usage_window(
            start=keep_since,
            end=datetime.max.replace(tzinfo=keep_since.tzinfo),
            interface=None,
        )
        evidence_rows = self.fetch_evidence_window(
            start=keep_since,
            end=datetime.max.replace(tzinfo=keep_since.tzinfo),
            interface=None,
        )
        temp_manager.insert_interface_samples(usage_rows)
        temp_manager.insert_evidence_events(evidence_rows)
        os.replace(temp_path, self.db_path)

    def database_size_mb(self) -> float:
        if not self.db_path.exists():
            return 0.0
        return self.db_path.stat().st_size / (1024 * 1024)

    def export_json(self, rows: list[dict[str, object]], destination: str | Path) -> None:
        Path(destination).write_text(json.dumps(rows, indent=2, default=str), encoding="utf-8")

    def export_csv(self, rows: list[dict[str, object]], destination: str | Path) -> None:
        fieldnames = list(rows[0].keys()) if rows else []
        with Path(destination).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

