from __future__ import annotations

import os
import re
from dataclasses import dataclass
from urllib.parse import urlparse

import requests

from physician_network_discovery.models import Lead, UNKNOWN, utc_now_iso


ZEROBOUNCE_ENDPOINT = "https://api-us.zerobounce.net/v2/validate"
EMAIL_RE = re.compile(r"^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$", re.IGNORECASE)
TEST_DOMAINS = {"example.com", "example.org", "example.net"}


@dataclass(frozen=True)
class EmailVerificationResult:
    status: str
    sub_status: str = UNKNOWN
    provider: str = "local"
    verified_at: str = UNKNOWN

    @property
    def is_deliverable(self) -> bool:
        return self.status == "valid"


class ZeroBounceVerifier:
    def __init__(
        self,
        api_key: str | None = None,
        client=requests,
        timeout_seconds: int = 30,
    ) -> None:
        self.api_key = api_key if api_key is not None else os.getenv("ZEROBOUNCE_API_KEY", "")
        self.client = client
        self.timeout_seconds = timeout_seconds

    def verify(self, email: str) -> EmailVerificationResult:
        local_failure = validate_email_locally(email)
        if local_failure:
            return local_failure
        if not self.api_key:
            raise RuntimeError("ZEROBOUNCE_API_KEY is required when --verify-emails is enabled.")
        response = self.client.get(
            ZEROBOUNCE_ENDPOINT,
            params={"api_key": self.api_key, "email": email, "timeout": self.timeout_seconds},
            timeout=self.timeout_seconds + 5,
        )
        response.raise_for_status()
        payload = response.json()
        status = str(payload.get("status") or "unknown").strip().lower()
        sub_status = str(payload.get("sub_status") or UNKNOWN).strip().lower()
        return EmailVerificationResult(
            status=status,
            sub_status=sub_status or UNKNOWN,
            provider="zerobounce",
            verified_at=utc_now_iso(),
        )


def validate_email_locally(email: str) -> EmailVerificationResult | None:
    normalized = (email or "").strip().lower()
    if not normalized or normalized == UNKNOWN or not EMAIL_RE.fullmatch(normalized):
        return EmailVerificationResult("invalid", "invalid_syntax", "local", utc_now_iso())
    domain = normalized.rsplit("@", 1)[1]
    if domain in TEST_DOMAINS or domain.endswith(".example"):
        return EmailVerificationResult("invalid", "test_domain", "local", utc_now_iso())
    return None


def apply_verification(lead: Lead, result: EmailVerificationResult) -> Lead:
    lead.email_verification_status = result.status
    lead.email_verification_sub_status = result.sub_status
    lead.email_verification_provider = result.provider
    lead.email_verified_at = result.verified_at
    lead.email_domain_matches_website = email_domain_matches_website(lead.public_email, lead.website)
    return lead


def email_domain_matches_website(email: str, website: str) -> str:
    if not email or email == UNKNOWN or "@" not in email or not website or website == UNKNOWN:
        return UNKNOWN
    email_domain = email.rsplit("@", 1)[1].lower().removeprefix("www.")
    website_domain = urlparse(website).netloc.lower().removeprefix("www.")
    if email_domain in {"gmail.com", "outlook.com", "hotmail.com", "yahoo.com", "icloud.com"}:
        return "free_email"
    return "yes" if email_domain == website_domain else "no"
