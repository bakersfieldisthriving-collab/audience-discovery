from __future__ import annotations

import re

from physician_network_discovery.models import Lead, NO, UNKNOWN, YES


EXCLUDE_PATTERNS = re.compile(
    r"\b(hospital|health system|urgent care|pharmacy|veterinary|animal clinic|dental|dentist|orthodont|"
    r"chiropractor|chiropractic)\b",
    re.IGNORECASE,
)
CHIROPRACTOR_ALLOWED_PATTERNS = re.compile(r"\b(glp-?1|semaglutide|tirzepatide|hormone|trt|testosterone)\b", re.IGNORECASE)


def assess_compliance_risk(text: str) -> str:
    lowered = text.lower()
    if any(term in lowered for term in ("patient portal", "medical record", "login", "sign in", "mychart")):
        return "high"
    return "low"


def is_excluded_surface(lead: Lead) -> bool:
    text = _lead_text(lead)
    if "chiropract" in text.lower() and CHIROPRACTOR_ALLOWED_PATTERNS.search(text):
        return False
    return bool(EXCLUDE_PATTERNS.search(text))


def calculate_wholesale_probability(lead: Lead) -> int:
    probability = 0
    if lead.GLP1_program == YES:
        probability += 20
    if lead.TRT_program == YES:
        probability += 15
    if lead.HRT_program == YES:
        probability += 12
    if lead.peptide_program == YES:
        probability += 15
    if lead.weight_loss_program == YES:
        probability += 10
    if "membership" in _lead_text(lead).lower():
        probability += 8
    if lead.multiple_locations == YES:
        probability += 10
    if lead.estimated_size != UNKNOWN and any(term in lead.estimated_size.lower() for term in ("providers", "physicians", "practitioners", "staff", "+")):
        probability += 7
    if lead.medical_director_name != UNKNOWN:
        probability += 7
    if lead.clinic_type in {"med_spa", "wellness_clinic", "longevity_clinic", "trt_clinic", "weight_loss_clinic", "functional_medicine"}:
        probability += 6
    if is_excluded_surface(lead):
        probability -= 60
    return max(0, min(100, probability))


def score_lead(lead: Lead, weights: dict[str, int]) -> Lead:
    score = 0
    if lead.GLP1_program == YES:
        score += weights.get("offers_glp1_services", 20)
    if lead.HRT_program == YES:
        score += weights.get("offers_hormone_optimization", 15)
    if lead.TRT_program == YES:
        score += weights.get("offers_trt", 15)
    if lead.peptide_program == YES:
        score += weights.get("offers_peptide_therapy", 15)
    if lead.multiple_locations == YES:
        score += weights.get("multiple_locations", 10)
    if lead.active_marketing_presence == YES:
        score += weights.get("active_marketing_presence", 10)
    if lead.weight_loss_program == YES:
        score += weights.get("dedicated_weight_loss_program", 10)
    if lead.owner_name != UNKNOWN or lead.medical_director_name != UNKNOWN or lead.public_email != UNKNOWN:
        score += weights.get("direct_owner_or_medical_contact", 5)
    if is_excluded_surface(lead):
        score = 0
        lead.status = "excluded"

    lead.wholesale_fit_score = max(0, min(100, score))
    lead.wholesale_probability = calculate_wholesale_probability(lead)
    lead.outreach_priority = _priority(lead)
    enrich_lead_recommendations(lead)
    return lead


def enrich_lead_recommendations(lead: Lead) -> None:
    strengths = []
    if lead.GLP1_program == YES:
        strengths.append("markets GLP-1 or injectable weight loss services")
    if lead.TRT_program == YES:
        strengths.append("offers TRT")
    if lead.HRT_program == YES:
        strengths.append("offers hormone optimization")
    if lead.peptide_program == YES:
        strengths.append("references peptide therapy")
    if lead.multiple_locations == YES:
        strengths.append("appears to have multiple locations")
    lead.why_good_wholesale_candidate = "; ".join(strengths) if strengths else UNKNOWN

    product_lines = []
    if lead.GLP1_program == YES or lead.weight_loss_program == YES:
        product_lines.append("weight management injectables support")
    if lead.TRT_program == YES or lead.HRT_program == YES:
        product_lines.append("hormone optimization support")
    if lead.peptide_program == YES:
        product_lines.append("peptide product line")
    if lead.IV_therapy_program == YES:
        product_lines.append("wellness and IV-adjacent support")
    lead.suggested_product_lines = "; ".join(product_lines) if product_lines else UNKNOWN

    if lead.wholesale_probability >= 85:
        lead.estimated_monthly_opportunity = "high"
    elif lead.wholesale_probability >= 65:
        lead.estimated_monthly_opportunity = "medium"
    elif lead.wholesale_probability > 0:
        lead.estimated_monthly_opportunity = "low"
    else:
        lead.estimated_monthly_opportunity = UNKNOWN

    lead.outreach_angle = (
        "Manual review: assess whether PNL wholesale supply can support existing injectable, hormone, or peptide service lines."
        if lead.wholesale_fit_score >= 75
        else "Manual review: verify clinical service mix and wholesale relevance before outreach."
    )
    if lead.medical_director_name != UNKNOWN:
        lead.first_contact_recommendation = f"Review medical director contact path for {lead.medical_director_name}."
    elif lead.owner_name != UNKNOWN:
        lead.first_contact_recommendation = f"Review owner contact path for {lead.owner_name}."
    elif lead.public_email != UNKNOWN:
        lead.first_contact_recommendation = "Review public email and website context before manual outreach."
    elif lead.contact_page != UNKNOWN:
        lead.first_contact_recommendation = "Review contact page before manual outreach."
    else:
        lead.first_contact_recommendation = "Find a public business contact before any outreach."


def _priority(lead: Lead) -> str:
    if lead.wholesale_probability >= 75 and lead.wholesale_fit_score >= 75:
        return "high"
    if lead.wholesale_probability >= 55 and lead.wholesale_fit_score >= 55:
        return "medium"
    return "low"


def _lead_text(lead: Lead) -> str:
    return " ".join(
        [
            lead.business_name,
            lead.clinic_type,
            lead.state,
            lead.city,
            lead.website,
            lead.domain,
            lead.services_offered,
            lead.search_category,
            lead.why_good_wholesale_candidate,
        ]
    )
