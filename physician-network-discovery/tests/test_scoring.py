from physician_network_discovery.ai.scoring import is_excluded_surface, score_lead
from physician_network_discovery.models import Lead


WEIGHTS = {
    "offers_glp1_services": 20,
    "offers_hormone_optimization": 15,
    "offers_trt": 15,
    "offers_peptide_therapy": 15,
    "multiple_locations": 10,
    "active_marketing_presence": 10,
    "dedicated_weight_loss_program": 10,
    "direct_owner_or_medical_contact": 5,
}


def test_wholesale_score_hits_requested_weights() -> None:
    lead = Lead(
        business_name="Peak Longevity Clinic",
        clinic_type="longevity_clinic",
        state="Texas",
        website="https://peak.example",
        public_email="hello@peak.example",
        services_offered="Semaglutide; GLP-1; TRT; Hormone optimization; Peptide therapy; Wellness memberships",
        GLP1_program="yes",
        HRT_program="yes",
        TRT_program="yes",
        peptide_program="yes",
        weight_loss_program="yes",
        multiple_locations="yes",
        active_marketing_presence="yes",
    )

    scored = score_lead(lead, WEIGHTS)

    assert scored.wholesale_fit_score == 100
    assert scored.wholesale_probability >= 75
    assert scored.outreach_priority == "high"
    assert "peptide product line" in scored.suggested_product_lines


def test_excludes_disallowed_healthcare_surfaces() -> None:
    lead = Lead(
        business_name="Regional Hospital",
        clinic_type="primary_care",
        website="https://hospital.example",
        services_offered="Large hospital and health system",
        GLP1_program="yes",
    )

    scored = score_lead(lead, WEIGHTS)

    assert is_excluded_surface(scored)
    assert scored.status == "excluded"
    assert scored.wholesale_fit_score == 0
