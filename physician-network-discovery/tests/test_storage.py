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
