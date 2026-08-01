from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

from physician_network_discovery.models import LEAD_FIELDS, Lead


PNL_APP_FIELDS = ["contact_name", "company_name", "email", "phone", "notes"]


def high_priority_filter(lead: Lead) -> bool:
    return (
        lead.status != "excluded"
        and lead.wholesale_probability >= 75
        and lead.wholesale_fit_score >= 75
        and bool(lead.source_urls)
    )


def verified_upload_filter(lead: Lead) -> bool:
    return (
        high_priority_filter(lead)
        and lead.public_email != "unknown"
        and lead.email_verification_status == "valid"
        and lead.email_suppressed != "yes"
        and lead.status not in {"uploaded", "contacted", "do_not_contact"}
    )


class CSVExporter:
    def __init__(self, output_dir: str | Path = "outputs", upload_batch_size: int | None = None) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.upload_batch_size = upload_batch_size

    def export_all(self, leads: list[Lead]) -> dict[str, int]:
        raw_count = self._write("leads_raw.csv", leads)
        eligible = [lead for lead in leads if lead.status != "excluded"]
        scored = sorted(eligible, key=lambda lead: (lead.wholesale_fit_score, lead.wholesale_probability), reverse=True)
        scored_count = self._write("leads_scored.csv", scored)
        high_priority = sorted(
            [lead for lead in scored if high_priority_filter(lead)],
            key=lambda lead: (lead.wholesale_probability, lead.wholesale_fit_score),
            reverse=True,
        )
        high_priority_count = self._write("high_priority_wholesale.csv", high_priority)
        verified_upload = [lead for lead in high_priority if verified_upload_filter(lead)]
        if self.upload_batch_size is not None:
            verified_upload = verified_upload[: max(0, self.upload_batch_size)]
        verified_upload_count = self._write("verified_upload_ready.csv", verified_upload)
        pnl_app_import_count = self._write_pnl_app_import(verified_upload)
        self._write_report(scored, high_priority)
        return {
            "raw": raw_count,
            "scored": scored_count,
            "high_priority": high_priority_count,
            "verified_upload_ready": verified_upload_count,
            "pnl_app_import": pnl_app_import_count,
        }

    def _write(self, filename: str, leads: list[Lead]) -> int:
        path = self.output_dir / filename
        written = 0
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=LEAD_FIELDS)
            writer.writeheader()
            for lead in leads:
                if not lead.source_urls:
                    continue
                writer.writerow(lead.to_dict())
                written += 1
        return written

    def _write_pnl_app_import(self, leads: list[Lead]) -> int:
        path = self.output_dir / "pnl_app_import.csv"
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=PNL_APP_FIELDS)
            writer.writeheader()
            for lead in leads:
                writer.writerow(_pnl_app_row(lead))
        return len(leads)

    def _write_report(self, leads: list[Lead], high_priority: list[Lead]) -> None:
        state_counts = Counter(lead.state for lead in leads if lead.state != "unknown")
        type_counts = Counter(lead.clinic_type for lead in leads if lead.clinic_type != "unknown")
        top_100 = sorted(leads, key=lambda lead: (lead.wholesale_probability, lead.wholesale_fit_score), reverse=True)[:100]
        lines = [
            "# Physician Network Discovery Summary Report",
            "",
            f"Total clinics discovered: {len(leads)}",
            f"High priority wholesale prospects: {len(high_priority)}",
            "",
            "## Clinics by State",
            *_format_counter(state_counts),
            "",
            "## Clinics by Clinic Type",
            *_format_counter(type_counts),
            "",
            "## Top 100 Wholesale Prospects",
            *_format_leads(top_100),
            "",
            "## Top Opportunities in California",
            *_format_leads(_top_by_state(leads, "California")),
            "",
            "## Top Opportunities in Texas",
            *_format_leads(_top_by_state(leads, "Texas")),
            "",
            "## Top Opportunities in Tennessee",
            *_format_leads(_top_by_state(leads, "Tennessee")),
            "",
        ]
        (self.output_dir / "summary_report.md").write_text("\n".join(lines), encoding="utf-8")


def _format_counter(counter: Counter[str]) -> list[str]:
    if not counter:
        return ["- None"]
    return [f"- {key}: {count}" for key, count in counter.most_common()]


def _format_leads(leads: list[Lead], limit: int = 100) -> list[str]:
    if not leads:
        return ["- None"]
    rows = []
    for index, lead in enumerate(leads[:limit], start=1):
        rows.append(
            f"{index}. {lead.business_name} | {lead.state} | {lead.clinic_type} | "
            f"fit {lead.wholesale_fit_score} | probability {lead.wholesale_probability} | {lead.website}"
        )
    return rows


def _top_by_state(leads: list[Lead], state: str) -> list[Lead]:
    return sorted(
        [lead for lead in leads if lead.state == state],
        key=lambda lead: (lead.wholesale_probability, lead.wholesale_fit_score),
        reverse=True,
    )[:25]


def _pnl_app_row(lead: Lead) -> dict[str, str]:
    contact_name = next(
        (
            name
            for name in (lead.owner_name, lead.medical_director_name)
            if name != "unknown"
        ),
        "Practice Manager",
    )
    location = ", ".join(part for part in (lead.city, lead.state) if part != "unknown")
    details = [
        f"Clinic type: {lead.clinic_type}",
        f"Location: {location}" if location else "",
        f"Services: {lead.services_offered}" if lead.services_offered != "unknown" else "",
        f"Wholesale fit: {lead.wholesale_fit_score}/100",
        f"Wholesale probability: {lead.wholesale_probability}/100",
        (
            f"Qualification: {lead.why_good_wholesale_candidate}"
            if lead.why_good_wholesale_candidate != "unknown"
            else ""
        ),
        f"Website: {lead.website}" if lead.website != "unknown" else "",
        f"Sources: {'; '.join(lead.source_urls)}",
        "Pre-import review required.",
    ]
    return {
        "contact_name": contact_name,
        "company_name": lead.business_name,
        "email": lead.public_email,
        "phone": "" if lead.phone == "unknown" else lead.phone,
        "notes": " | ".join(detail for detail in details if detail),
    }
