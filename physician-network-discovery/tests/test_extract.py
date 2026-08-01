from physician_network_discovery.crawl.extract import choose_best_public_email, extract_signals, parse_html


def test_extract_public_clinic_signals() -> None:
    html = """
    <html>
      <head><title>Peak Longevity Clinic</title></head>
      <body>
        <p>Austin, TX</p>
        <p>Medical weight loss with Semaglutide, GLP-1, TRT, hormone optimization, peptide therapy, and IV therapy.</p>
        <p>Founder: Dr. Jane Smith. Medical Director: Dr. Alan Jones.</p>
        <p>Multiple locations and wellness memberships.</p>
        <p>Call 555-123-4567 or email hello@peak.example</p>
        <a href="/contact">Contact</a>
      </body>
    </html>
    """
    page = parse_html("https://peak.example", html)
    signals = extract_signals(page, "texas_longevity_clinic")

    assert signals.clinic_type == "longevity_clinic"
    assert signals.state == "Texas"
    assert signals.city == "Austin"
    assert signals.public_email == "hello@peak.example"
    assert signals.phone == "555-123-4567"
    assert signals.GLP1_program == "yes"
    assert signals.TRT_program == "yes"
    assert signals.peptide_program == "yes"
    assert signals.multiple_locations == "yes"


def test_prefers_first_party_email_over_unrelated_page_email() -> None:
    selected = choose_best_public_email(
        ["tracking@sentry.io", "owner@gmail.com", "info@clinic.com"],
        "https://clinic.com",
    )

    assert selected == "info@clinic.com"
