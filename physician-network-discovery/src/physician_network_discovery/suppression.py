from __future__ import annotations

import csv
from pathlib import Path

from physician_network_discovery.models import Lead


EMAIL_COLUMNS = ("public_email", "email", "email_address", "recipient")


def load_suppressed_emails(path: str | Path) -> set[str]:
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(f"Suppression file not found: {source}")
    if source.suffix.lower() != ".csv":
        return {
            line.strip().lower()
            for line in source.read_text(encoding="utf-8-sig").splitlines()
            if "@" in line
        }

    with source.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        headers = {header.lower(): header for header in (reader.fieldnames or [])}
        email_header = next((headers[name] for name in EMAIL_COLUMNS if name in headers), None)
        if email_header is None:
            raise ValueError(
                "Suppression CSV must contain one of these columns: " + ", ".join(EMAIL_COLUMNS)
            )
        return {
            row[email_header].strip().lower()
            for row in reader
            if row.get(email_header) and "@" in row[email_header]
        }


def apply_suppression(leads: list[Lead], suppressed_emails: set[str]) -> int:
    suppressed = 0
    for lead in leads:
        if lead.public_email.lower() in suppressed_emails:
            lead.email_suppressed = "yes"
            lead.email_suppression_reason = "prior_bounce_or_manual_suppression"
            suppressed += 1
    return suppressed
