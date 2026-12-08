"""Quick SQLite viewer for the custody assistant database.

Usage:
  python scripts/view_db.py
  python scripts/view_db.py --db data/custody.db --show-samples --show-requests --show-incidents
"""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path


CORE_TABLES = ("custodians", "samples", "custody_events", "transfer_requests", "incidents")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Inspect custody SQLite database contents.")
    parser.add_argument("--db", type=Path, default=Path("data/custody.db"), help="Path to SQLite database file")
    parser.add_argument("--show-samples", action="store_true", help="Print sample summary rows")
    parser.add_argument("--show-requests", action="store_true", help="Print transfer request rows")
    parser.add_argument("--show-incidents", action="store_true", help="Print incident rows")
    return parser.parse_args()


def table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (name,),
    ).fetchone()
    return row is not None


def print_counts(conn: sqlite3.Connection) -> None:
    print("\n== Row Counts ==")
    for table in CORE_TABLES:
        if not table_exists(conn, table):
            print(f"- {table}: (missing)")
            continue
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"- {table}: {count}")


def print_samples(conn: sqlite3.Connection) -> None:
    print("\n== Samples ==")
    rows = conn.execute(
        "SELECT sample_id, site_code, current_custodian_id, stage, status "
        "FROM samples ORDER BY sample_id"
    ).fetchall()
    if not rows:
        print("(none)")
        return
    for row in rows:
        print(
            f"- {row['sample_id']} | site={row['site_code']} | "
            f"holder={row['current_custodian_id']} | stage={row['stage']} | status={row['status']}"
        )


def print_requests(conn: sqlite3.Connection) -> None:
    print("\n== Transfer Requests ==")
    rows = conn.execute(
        "SELECT request_id, sample_id, from_custodian_id, to_custodian_id, status, requested_at "
        "FROM transfer_requests ORDER BY request_id"
    ).fetchall()
    if not rows:
        print("(none)")
        return
    for row in rows:
        print(
            f"- #{row['request_id']} | sample={row['sample_id']} | "
            f"{row['from_custodian_id']} -> {row['to_custodian_id']} | "
            f"status={row['status']} | requested_at={row['requested_at']}"
        )


def print_incidents(conn: sqlite3.Connection) -> None:
    print("\n== Incidents ==")
    rows = conn.execute(
        "SELECT incident_id, sample_id, kind, detail, recorded_at "
        "FROM incidents ORDER BY incident_id"
    ).fetchall()
    if not rows:
        print("(none)")
        return
    for row in rows:
        print(
            f"- #{row['incident_id']} | sample={row['sample_id']} | "
            f"kind={row['kind']} | {row['detail']} | at={row['recorded_at']}"
        )


def main() -> int:
    args = parse_args()
    if not args.db.exists():
        print(f"Database file not found: {args.db}")
        return 2

    conn = sqlite3.connect(str(args.db))
    conn.row_factory = sqlite3.Row
    try:
        print(f"DB: {args.db}")
        print_counts(conn)
        if args.show_samples:
            print_samples(conn)
        if args.show_requests:
            print_requests(conn)
        if args.show_incidents:
            print_incidents(conn)
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
