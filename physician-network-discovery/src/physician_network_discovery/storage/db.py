from __future__ import annotations

import sqlite3
from pathlib import Path

from physician_network_discovery.models import LEAD_FIELDS, UNKNOWN, Lead, normalize_domain, utc_now_iso


class LeadStore:
    def __init__(self, db_path: str | Path = "outputs/leads.sqlite") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row
        self.create_tables()

    def close(self) -> None:
        self.connection.close()

    def create_tables(self) -> None:
        column_types = {
            "wholesale_fit_score": "INTEGER NOT NULL",
            "wholesale_probability": "INTEGER NOT NULL",
            "created_at": "TEXT NOT NULL",
            "updated_at": "TEXT NOT NULL",
        }
        columns = ["id INTEGER PRIMARY KEY AUTOINCREMENT"]
        columns.extend(f"{field} {column_types.get(field, 'TEXT NOT NULL')}" for field in LEAD_FIELDS)
        columns.append("UNIQUE(domain, business_name)")
        self.connection.execute(f"CREATE TABLE IF NOT EXISTS leads ({', '.join(columns)})")
        self._migrate_columns()
        self.connection.commit()

    def _migrate_columns(self) -> None:
        existing = {row["name"] for row in self.connection.execute("PRAGMA table_info(leads)").fetchall()}
        for field in LEAD_FIELDS:
            if field not in existing:
                column_type = "INTEGER NOT NULL DEFAULT 0" if field in {"wholesale_fit_score", "wholesale_probability"} else "TEXT NOT NULL DEFAULT 'unknown'"
                self.connection.execute(f"ALTER TABLE leads ADD COLUMN {field} {column_type}")

    def upsert_lead(self, lead: Lead) -> Lead:
        lead.domain = normalize_domain(lead.domain)
        incoming = lead.to_dict()
        existing = self._find_existing(lead)
        if existing:
            merged_sources = sorted(set(existing.source_urls + lead.source_urls))
            incoming_email = lead.public_email.lower()
            existing_email = existing.public_email.lower()
            if incoming_email == UNKNOWN and existing_email != UNKNOWN:
                lead.public_email = existing.public_email
                incoming_email = existing_email
            if incoming_email == existing_email and lead.email_verification_status in {"unverified", UNKNOWN}:
                lead.email_verification_status = existing.email_verification_status
                lead.email_verification_sub_status = existing.email_verification_sub_status
                lead.email_verification_provider = existing.email_verification_provider
                lead.email_verified_at = existing.email_verified_at
                lead.email_domain_matches_website = existing.email_domain_matches_website
            lead.created_at = existing.created_at
            lead.updated_at = utc_now_iso()
            lead.source_urls = merged_sources
            lead.status = existing.status if existing.status not in {"new", "unknown"} else lead.status
            data = lead.to_dict()
            assignments = ", ".join(f"{field}=?" for field in LEAD_FIELDS if field != "created_at")
            values = [data[field] for field in LEAD_FIELDS if field != "created_at"]
            values.extend([existing.domain, existing.business_name])
            self.connection.execute(
                f"UPDATE leads SET {assignments} WHERE domain=? AND business_name=?",
                values,
            )
        else:
            placeholders = ", ".join("?" for _ in LEAD_FIELDS)
            self.connection.execute(
                f"INSERT INTO leads ({', '.join(LEAD_FIELDS)}) VALUES ({placeholders})",
                [incoming[field] for field in LEAD_FIELDS],
            )
        self.connection.commit()
        return lead

    def _find_existing(self, lead: Lead) -> Lead | None:
        row = self.connection.execute(
            "SELECT * FROM leads WHERE domain=? AND business_name=?",
            (lead.domain, lead.business_name),
        ).fetchone()
        if row:
            return Lead.from_row(dict(row))
        if lead.domain != "unknown":
            row = self.connection.execute(
                "SELECT * FROM leads WHERE domain=? ORDER BY id LIMIT 1",
                (lead.domain,),
            ).fetchone()
            if row:
                return Lead.from_row(dict(row))
        return None

    def list_leads(self) -> list[Lead]:
        rows = self.connection.execute(
            "SELECT * FROM leads ORDER BY wholesale_probability DESC, wholesale_fit_score DESC, updated_at DESC"
        ).fetchall()
        return [Lead.from_row(dict(row)) for row in rows]

    def mark_status_by_emails(self, emails: set[str], status: str) -> int:
        updated = 0
        timestamp = utc_now_iso()
        for email in emails:
            cursor = self.connection.execute(
                "UPDATE leads SET status=?, updated_at=? WHERE lower(public_email)=?",
                (status, timestamp, email.lower()),
            )
            updated += cursor.rowcount
        self.connection.commit()
        return updated
