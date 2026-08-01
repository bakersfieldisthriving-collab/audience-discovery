from physician_network_discovery.email_verification import (
    EmailVerificationResult,
    ZeroBounceVerifier,
    apply_verification,
    email_domain_matches_website,
    validate_email_locally,
)
from physician_network_discovery.models import Lead


class FakeResponse:
    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, str]:
        return {"status": "valid", "sub_status": ""}


class FakeClient:
    def get(self, url, params, timeout):
        assert params["email"] == "info@clinic.example.org"
        assert params["api_key"] == "key"
        return FakeResponse()


def test_local_validation_rejects_bad_and_test_addresses() -> None:
    assert validate_email_locally("not-an-email").sub_status == "invalid_syntax"
    assert validate_email_locally("test@example.com").sub_status == "test_domain"
    assert validate_email_locally("info@realclinic.com") is None


def test_zerobounce_valid_result_is_applied_to_lead() -> None:
    verifier = ZeroBounceVerifier(api_key="key", client=FakeClient())
    result = verifier.verify("info@clinic.example.org")
    lead = Lead(website="https://clinic.example.org", public_email="info@clinic.example.org")

    apply_verification(lead, result)

    assert result == EmailVerificationResult("valid", "unknown", "zerobounce", result.verified_at)
    assert lead.email_verification_status == "valid"
    assert lead.email_domain_matches_website == "yes"


def test_domain_match_marks_free_mail_separately() -> None:
    assert email_domain_matches_website("clinic@gmail.com", "https://clinic.com") == "free_email"
    assert email_domain_matches_website("info@other.com", "https://clinic.com") == "no"
