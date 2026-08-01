from physician_network_discovery.models import Lead
from physician_network_discovery.suppression import apply_suppression, load_suppressed_emails


def test_load_and_apply_csv_suppression(tmp_path) -> None:
    path = tmp_path / "bounces.csv"
    path.write_text("recipient,reason\nBOUNCE@EXAMPLE.COM,hard bounce\n", encoding="utf-8")
    leads = [
        Lead(business_name="Bounced", public_email="bounce@example.com"),
        Lead(business_name="Good", public_email="good@example.com"),
    ]

    count = apply_suppression(leads, load_suppressed_emails(path))

    assert count == 1
    assert leads[0].email_suppressed == "yes"
    assert leads[0].email_suppression_reason == "prior_bounce_or_manual_suppression"
    assert leads[1].email_suppressed == "no"
