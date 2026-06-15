from __future__ import annotations

import json
import os
from typing import Any

from physician_network_discovery.ai.scoring import assess_compliance_risk, score_lead
from physician_network_discovery.crawl.extract import extract_signals
from physician_network_discovery.models import Lead, PageContent, SearchResult, domain_from_url


CLINIC_TYPES = [
    "med_spa",
    "wellness_clinic",
    "longevity_clinic",
    "trt_clinic",
    "weight_loss_clinic",
    "functional_medicine",
    "concierge_medicine",
    "anti_aging",
    "regenerative_medicine",
    "hormone_clinic",
    "iv_therapy",
    "telehealth",
    "primary_care",
    "other",
]

STRUCTURED_OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        field: {"type": "string"}
        for field in (
            "business_name",
            "clinic_type",
            "state",
            "city",
            "website",
            "phone",
            "public_email",
            "contact_page",
            "owner_name",
            "medical_director_name",
            "services_offered",
            "weight_loss_program",
            "TRT_program",
            "peptide_program",
            "GLP1_program",
            "HRT_program",
            "IV_therapy_program",
            "telehealth",
            "multiple_locations",
            "estimated_size",
            "source_urls",
        )
    },
    "required": [
        "business_name",
        "clinic_type",
        "state",
        "city",
        "website",
        "phone",
        "public_email",
        "contact_page",
        "owner_name",
        "medical_director_name",
        "services_offered",
        "weight_loss_program",
        "TRT_program",
        "peptide_program",
        "GLP1_program",
        "HRT_program",
        "IV_therapy_program",
        "telehealth",
        "multiple_locations",
        "estimated_size",
        "source_urls",
    ],
    "additionalProperties": False,
}
STRUCTURED_OUTPUT_SCHEMA["properties"]["source_urls"] = {"type": "array", "items": {"type": "string"}}


class LeadClassifier:
    def __init__(self, scoring_weights: dict[str, int], openai_api_key: str | None = None) -> None:
        self.scoring_weights = scoring_weights
        self.openai_api_key = openai_api_key if openai_api_key is not None else os.getenv("OPENAI_API_KEY")
        self.warning: str | None = None

    def classify(self, result: SearchResult, page: PageContent | None = None) -> Lead:
        if self.openai_api_key:
            lead = self._classify_with_openai(result, page)
        else:
            self.warning = "OPENAI_API_KEY is not configured; using deterministic local classification."
            lead = self._classify_locally(result, page)
        return score_lead(lead, self.scoring_weights)

    def _classify_with_openai(self, result: SearchResult, page: PageContent | None = None) -> Lead:
        try:
            from openai import OpenAI  # type: ignore
        except ImportError:
            self.warning = "OpenAI package is not installed; using deterministic local classification."
            return self._classify_locally(result, page)

        prompt_payload = {
            "search_result": result.__dict__,
            "page": page.__dict__ if page else None,
            "rules": [
                "Use unknown for missing values and do not invent facts.",
                "Use only public business information from public pages. Do not collect patient data or protected health information.",
                f"clinic_type must be one of: {', '.join(CLINIC_TYPES)}.",
                "Boolean program fields must be yes, no, or unknown.",
                "Detect public signals for GLP-1, semaglutide, tirzepatide, peptide therapy, TRT, HRT, weight loss, IV therapy, telehealth, multiple locations, owner, and medical director.",
                "Exclude login-required, patient portal, and private content.",
            ],
        }
        try:
            client = OpenAI(api_key=self.openai_api_key)
            response = client.responses.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
                input=[
                    {"role": "system", "content": "Classify public clinic wholesale prospects as strict JSON."},
                    {"role": "user", "content": json.dumps(prompt_payload)},
                ],
                text={
                    "format": {
                        "type": "json_schema",
                        "name": "clinic_lead_classification",
                        "schema": STRUCTURED_OUTPUT_SCHEMA,
                        "strict": True,
                    }
                },
            )
            parsed = json.loads(response.output_text)
            parsed["domain"] = domain_from_url(parsed.get("website", result.url))
            parsed["search_category"] = result.category
            return Lead(**parsed)
        except Exception as exc:  # pragma: no cover - external API fallback path
            self.warning = f"OpenAI classification failed; using deterministic local fallback: {exc}"
            return self._classify_locally(result, page)

    def _classify_locally(self, result: SearchResult, page: PageContent | None = None) -> Lead:
        if page:
            signals = extract_signals(page, result.category)
            text = " ".join([page.title, page.meta_description, page.text, result.snippet])
            business_name = page.title if page.title != "unknown" else result.title
            website = page.url
        else:
            pseudo_page = PageContent(
                url=result.url,
                title=result.title,
                meta_description=result.snippet,
                text=result.snippet,
                links=[],
            )
            signals = extract_signals(pseudo_page, result.category)
            text = " ".join([result.title, result.snippet])
            business_name = result.title
            website = result.url

        compliance_risk = assess_compliance_risk(text)
        status = "excluded" if compliance_risk == "high" else "new"
        return Lead(
            business_name=business_name,
            clinic_type=signals.clinic_type,
            state=signals.state,
            city=signals.city,
            website=website,
            domain=domain_from_url(website),
            phone=signals.phone,
            public_email=signals.public_email,
            contact_page=signals.contact_page,
            owner_name=signals.owner_name,
            medical_director_name=signals.medical_director_name,
            services_offered=signals.services_offered,
            weight_loss_program=signals.weight_loss_program,
            TRT_program=signals.TRT_program,
            peptide_program=signals.peptide_program,
            GLP1_program=signals.GLP1_program,
            HRT_program=signals.HRT_program,
            IV_therapy_program=signals.IV_therapy_program,
            telehealth=signals.telehealth,
            multiple_locations=signals.multiple_locations,
            estimated_size=signals.estimated_size,
            search_category=result.category,
            active_marketing_presence=signals.active_marketing_presence,
            source_urls=signals.source_urls or [website],
            status=status,
        )
