from physician_network_discovery.models import Lead
from physician_network_discovery.storage.db import LeadStore


def test_store_upserts_by_domain_and_business_name(tmp_path) -> None:
    store = LeadStore(tmp_path / "leads.sqlite")
    try:
        store.upsert_lead(
            Lead(
                business_name="Example Clinic",
                website="https://www.example.com",
                clinic_type="med_spa",
                wholesale_probability=80,
                source_urls=["https://www.example.com"],
            )
        )
        store.upsert_lead(
            Lead(
                business_name="Different Page Title",
                website="https://www.example.com/contact",
                clinic_type="wellness_clinic",
                source_urls=["https://www.example.com/contact"],
            )
        )
        leads = store.list_leads()
    finally:
        store.close()

    assert len(leads) == 1
    assert sorted(leads[0].source_urls) == [
        "https://www.example.com",
        "https://www.example.com/contact",
    ]
    assert leads[0].clinic_type == "wellness_clinic"


def test_store_preserves_verification_until_email_changes(tmp_path) -> None:
    store = LeadStore(tmp_path / "leads.sqlite")
    try:
        store.upsert_lead(
            Lead(
                business_name="Example Clinic",
                website="https://www.example.com",
                public_email="hello@example.com",
                email_verification_status="valid",
                email_verification_provider="zerobounce",
            )
        )
        store.upsert_lead(
            Lead(
                business_name="Example Clinic",
                website="https://www.example.com/contact",
            )
        )
        preserved = store.list_leads()[0]

        store.upsert_lead(
            Lead(
                business_name="Example Clinic",
                website="https://www.example.com/team",
                public_email="owner@example.com",
            )
        )
        changed = store.list_leads()[0]
    finally:
        store.close()

    assert preserved.public_email == "hello@example.com"
    assert preserved.email_verification_status == "valid"
    assert preserved.email_verification_provider == "zerobounce"
    assert changed.public_email == "owner@example.com"
    assert changed.email_verification_status == "unverified"


def test_store_marks_uploaded_by_email(tmp_path) -> None:
    store = LeadStore(tmp_path / "leads.sqlite")
    try:
        store.upsert_lead(Lead(business_name="One", public_email="one@example.com"))
        store.upsert_lead(Lead(business_name="Two", public_email="two@example.com"))

        updated = store.mark_status_by_emails({"ONE@EXAMPLE.COM"}, "uploaded")
        leads = {lead.public_email: lead for lead in store.list_leads()}
    finally:
        store.close()

    assert updated == 1
    assert leads["one@example.com"].status == "uploaded"
    assert leads["two@example.com"].status == "new"
