import csv

from physician_network_discovery.export.csv_exporter import CSVExporter
from physician_network_discovery.models import Lead


def test_csv_export_outputs_high_priority_and_report(tmp_path) -> None:
    leads = [
        Lead(
            business_name="High Fit Clinic",
            clinic_type="med_spa",
            state="California",
            website="https://high.example",
            wholesale_fit_score=90,
            wholesale_probability=85,
            outreach_priority="high",
            source_urls=["https://high.example"],
        ),
        Lead(
            business_name="Low Fit Clinic",
            clinic_type="primary_care",
            state="Texas",
            website="https://low.example",
            wholesale_fit_score=40,
            wholesale_probability=30,
            source_urls=["https://low.example"],
        ),
    ]

    counts = CSVExporter(tmp_path).export_all(leads)

    assert counts == {"raw": 2, "scored": 2, "high_priority": 1}
    with (tmp_path / "high_priority_wholesale.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert rows[0]["business_name"] == "High Fit Clinic"
    assert rows[0]["wholesale_probability"] == "85"
    assert (tmp_path / "summary_report.md").exists()
