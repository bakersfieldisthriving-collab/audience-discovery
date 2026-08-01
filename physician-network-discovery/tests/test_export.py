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

    assert counts == {
        "raw": 2,
        "scored": 2,
        "high_priority": 1,
        "verified_upload_ready": 0,
    }
    with (tmp_path / "high_priority_wholesale.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert rows[0]["business_name"] == "High Fit Clinic"
    assert rows[0]["wholesale_probability"] == "85"
    assert (tmp_path / "summary_report.md").exists()
    assert (tmp_path / "verified_upload_ready.csv").exists()


def test_verified_upload_requires_valid_mailbox(tmp_path) -> None:
    lead = Lead(
        business_name="Verified Clinic",
        clinic_type="trt_clinic",
        state="Texas",
        website="https://verified.example",
        public_email="sales@verified.example",
        email_verification_status="valid",
        wholesale_fit_score=90,
        wholesale_probability=90,
        source_urls=["https://verified.example/contact"],
    )

    counts = CSVExporter(tmp_path).export_all([lead])

    assert counts["verified_upload_ready"] == 1


def test_verified_upload_excludes_suppressed_mailbox(tmp_path) -> None:
    lead = Lead(
        business_name="Suppressed Clinic",
        website="https://suppressed.example",
        public_email="hello@suppressed.example",
        email_verification_status="valid",
        email_suppressed="yes",
        wholesale_fit_score=90,
        wholesale_probability=90,
        source_urls=["https://suppressed.example/contact"],
    )

    counts = CSVExporter(tmp_path).export_all([lead])

    assert counts["verified_upload_ready"] == 0


def test_verified_upload_caps_batch_and_excludes_uploaded(tmp_path) -> None:
    leads = [
        Lead(
            business_name=f"Clinic {index}",
            website=f"https://clinic{index}.example",
            public_email=f"hello{index}@clinic.example",
            email_verification_status="valid",
            wholesale_fit_score=90,
            wholesale_probability=90,
            status="uploaded" if index == 0 else "new",
            source_urls=[f"https://clinic{index}.example/contact"],
        )
        for index in range(4)
    ]

    counts = CSVExporter(tmp_path, upload_batch_size=2).export_all(leads)

    assert counts["verified_upload_ready"] == 2
    with (tmp_path / "verified_upload_ready.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert all(row["status"] == "new" for row in rows)
