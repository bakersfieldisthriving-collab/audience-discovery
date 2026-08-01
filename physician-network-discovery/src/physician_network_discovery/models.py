from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse


UNKNOWN = "unknown"
YES = "yes"
NO = "no"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def unknown_if_blank(value: Any) -> str:
    if value is None:
        return UNKNOWN
    text = str(value).strip()
    return text if text else UNKNOWN


def yes_no_unknown(value: Any) -> str:
    text = unknown_if_blank(value).lower()
    if text in {"true", "yes", "y", "1"}:
        return YES
    if text in {"false", "no", "n", "0"}:
        return NO
    return UNKNOWN


def domain_from_url(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return host or UNKNOWN


def normalize_domain(domain: str) -> str:
    normalized = unknown_if_blank(domain).lower()
    return normalized[4:] if normalized.startswith("www.") else normalized


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str = UNKNOWN
    category: str = UNKNOWN
    domain: str = UNKNOWN
    source: str = "search"

    def __post_init__(self) -> None:
        self.title = unknown_if_blank(self.title)
        self.url = unknown_if_blank(self.url)
        self.snippet = unknown_if_blank(self.snippet)
        self.category = unknown_if_blank(self.category)
        if self.domain == UNKNOWN and self.url != UNKNOWN:
            self.domain = domain_from_url(self.url)
        self.domain = normalize_domain(self.domain)
        self.source = unknown_if_blank(self.source)


@dataclass
class PageContent:
    url: str
    title: str = UNKNOWN
    meta_description: str = UNKNOWN
    text: str = UNKNOWN
    links: list[str] = field(default_factory=list)
    source_urls: list[str] = field(default_factory=list)


@dataclass
class ExtractedSignals:
    clinic_type: str = "other"
    state: str = UNKNOWN
    city: str = UNKNOWN
    phone: str = UNKNOWN
    public_email: str = UNKNOWN
    contact_page: str = UNKNOWN
    owner_name: str = UNKNOWN
    medical_director_name: str = UNKNOWN
    services_offered: str = UNKNOWN
    weight_loss_program: str = UNKNOWN
    TRT_program: str = UNKNOWN
    peptide_program: str = UNKNOWN
    GLP1_program: str = UNKNOWN
    HRT_program: str = UNKNOWN
    IV_therapy_program: str = UNKNOWN
    telehealth: str = UNKNOWN
    multiple_locations: str = UNKNOWN
    estimated_size: str = UNKNOWN
    active_marketing_presence: str = UNKNOWN
    source_urls: list[str] = field(default_factory=list)


@dataclass
class Lead:
    business_name: str = UNKNOWN
    clinic_type: str = "other"
    state: str = UNKNOWN
    city: str = UNKNOWN
    website: str = UNKNOWN
    domain: str = UNKNOWN
    phone: str = UNKNOWN
    public_email: str = UNKNOWN
    email_verification_status: str = "unverified"
    email_verification_sub_status: str = UNKNOWN
    email_verification_provider: str = UNKNOWN
    email_verified_at: str = UNKNOWN
    email_domain_matches_website: str = UNKNOWN
    email_suppressed: str = NO
    email_suppression_reason: str = UNKNOWN
    contact_page: str = UNKNOWN
    owner_name: str = UNKNOWN
    medical_director_name: str = UNKNOWN
    services_offered: str = UNKNOWN
    weight_loss_program: str = UNKNOWN
    TRT_program: str = UNKNOWN
    peptide_program: str = UNKNOWN
    GLP1_program: str = UNKNOWN
    HRT_program: str = UNKNOWN
    IV_therapy_program: str = UNKNOWN
    telehealth: str = UNKNOWN
    multiple_locations: str = UNKNOWN
    estimated_size: str = UNKNOWN
    wholesale_fit_score: int = 0
    wholesale_probability: int = 0
    outreach_priority: str = UNKNOWN
    source_urls: list[str] = field(default_factory=list)
    status: str = "new"
    why_good_wholesale_candidate: str = UNKNOWN
    suggested_product_lines: str = UNKNOWN
    estimated_monthly_opportunity: str = UNKNOWN
    outreach_angle: str = UNKNOWN
    first_contact_recommendation: str = UNKNOWN
    search_category: str = UNKNOWN
    active_marketing_presence: str = UNKNOWN
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def __post_init__(self) -> None:
        for field_name in (
            "business_name",
            "clinic_type",
            "state",
            "city",
            "website",
            "domain",
            "phone",
            "public_email",
            "email_verification_status",
            "email_verification_sub_status",
            "email_verification_provider",
            "email_verified_at",
            "email_domain_matches_website",
            "email_suppression_reason",
            "contact_page",
            "owner_name",
            "medical_director_name",
            "services_offered",
            "estimated_size",
            "outreach_priority",
            "status",
            "why_good_wholesale_candidate",
            "suggested_product_lines",
            "estimated_monthly_opportunity",
            "outreach_angle",
            "first_contact_recommendation",
            "search_category",
            "active_marketing_presence",
        ):
            setattr(self, field_name, unknown_if_blank(getattr(self, field_name)))
        for field_name in (
            "weight_loss_program",
            "TRT_program",
            "peptide_program",
            "GLP1_program",
            "HRT_program",
            "IV_therapy_program",
            "telehealth",
            "multiple_locations",
            "email_suppressed",
        ):
            setattr(self, field_name, yes_no_unknown(getattr(self, field_name)))
        if self.domain == UNKNOWN and self.website != UNKNOWN:
            self.domain = domain_from_url(self.website)
        self.domain = normalize_domain(self.domain)
        self.wholesale_fit_score = max(0, min(100, int(self.wholesale_fit_score or 0)))
        self.wholesale_probability = max(0, min(100, int(self.wholesale_probability or 0)))
        self.source_urls = [url for url in self.source_urls if unknown_if_blank(url) != UNKNOWN]
        if not self.source_urls and self.website != UNKNOWN:
            self.source_urls = [self.website]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["source_urls"] = ";".join(self.source_urls)
        return data

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> "Lead":
        data = {field: row[field] for field in LEAD_FIELDS if field in row}
        source_urls = data.get("source_urls") or ""
        if isinstance(source_urls, str):
            data["source_urls"] = [url for url in source_urls.split(";") if url]
        return cls(**data)


LEAD_FIELDS = [
    "business_name",
    "clinic_type",
    "state",
    "city",
    "website",
    "phone",
    "public_email",
    "email_verification_status",
    "email_verification_sub_status",
    "email_verification_provider",
    "email_verified_at",
    "email_domain_matches_website",
    "email_suppressed",
    "email_suppression_reason",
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
    "wholesale_fit_score",
    "outreach_priority",
    "source_urls",
    "status",
    "wholesale_probability",
    "why_good_wholesale_candidate",
    "suggested_product_lines",
    "estimated_monthly_opportunity",
    "outreach_angle",
    "first_contact_recommendation",
    "search_category",
    "active_marketing_presence",
    "domain",
    "created_at",
    "updated_at",
]
