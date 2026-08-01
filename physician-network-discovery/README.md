# Physician Network Discovery

Physician Network Discovery is a compliant public prospect discovery tool for Physician Network Labs (PNL). It finds, scores, stores, and exports wholesale prospects among clinics and healthcare businesses that publicly market peptide-adjacent, GLP-1, hormone, TRT, wellness, longevity, IV therapy, and weight loss services.

The tool does not send outreach or generate emails. Exports are prepared for manual review only.

## Compliance Rules

- Collect only public business information.
- Do not scrape patient information or protected health information.
- Do not access login-required, paywalled, patient portal, or private content.
- Respect `robots.txt` where page fetching is implemented.
- Collect only public business contact information.
- Every lead must include source URLs.
- Manual review is required before outreach.
- Do not auto-send emails.

## Target States

- California
- Texas
- Tennessee

## Target Clinic Types

- `med_spa`
- `wellness_clinic`
- `longevity_clinic`
- `trt_clinic`
- `weight_loss_clinic`
- `functional_medicine`
- `concierge_medicine`
- `anti_aging`
- `regenerative_medicine`
- `hormone_clinic`
- `iv_therapy`
- `telehealth`
- `primary_care`
- `other`

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Environment Variables

- `OPENAI_API_KEY`: optional. If missing, deterministic local classification and scoring are used.
- `OPENAI_MODEL`: optional. Defaults to `gpt-4.1-mini` when OpenAI classification is used.
- `SERPAPI_API_KEY`: required for real Google search through SerpAPI.
- `ZEROBOUNCE_API_KEY`: required for mailbox verification and upload-ready exports.

## Example Commands

```powershell
python -m physician_network_discovery.main --dry-run --limit 10
python -m physician_network_discovery.main --category california_med_spa --limit 25
python -m physician_network_discovery.main --provider serpapi --category texas_weight_loss_clinic --limit 100
python -m physician_network_discovery.main --provider serpapi --verify-emails --limit 100
python -m physician_network_discovery.main --provider serpapi --production-queries --query-offset 20 --verify-emails --upload-batch-size 125 --limit 900
python -m physician_network_discovery.main --export-only --suppression-file outputs/bounces.csv
python -m physician_network_discovery.main --export-only --mark-uploaded-from outputs/verified_upload_ready.csv
python -m physician_network_discovery.main --export-only
```

By default, the CLI uses deterministic mock search results. With `--provider serpapi`, it searches Google through SerpAPI using configured state/category seed queries, deduplicates by URL and domain, then fetches public pages with robots checks before classification, scoring, SQLite storage, CSV export, and report generation.

For recurring production runs, `--production-queries` interleaves California, Tennessee, and Texas searches while expanding into major cities and high-intent injectable, peptide, TRT, and hormone signals. Use a different `--query-offset` for each run so the same top markets are not queried first every week. `--per-query-limit` defaults to 10 to prevent one broad query from consuming the full batch.

Set `--upload-batch-size 125` for a weekly batch. Only new, high-priority, valid, non-suppressed mailboxes are included. After the app confirms a successful import, use `--mark-uploaded-from` with that exact CSV; those addresses remain in reporting history but cannot enter a later upload-ready batch.

## Outputs

CSV and report exports are written to `outputs/`:

- `leads_raw.csv`: all stored public business leads, including excluded records marked by status.
- `leads_scored.csv`: non-excluded leads sorted by wholesale fit and probability.
- `high_priority_wholesale.csv`: leads where `wholesale_probability >= 75` and `wholesale_fit_score >= 75`.
- `verified_upload_ready.csv`: high-priority leads whose mailbox status is `valid` according to ZeroBounce. Catch-all, unknown, abuse, spamtrap, do-not-mail, invalid, and previously suppressed addresses are excluded.
- `pnl_app_import.csv`: the same reviewed upload-ready cohort mapped to the PNL Accounts app's exact `contact_name`, `company_name`, `email`, `phone`, and `notes` columns. Import only after manual review because the app can send its Initial Outreach template automatically after lead creation.
- `summary_report.md`: total clinics discovered, clinics by state, clinics by clinic type, top 100 wholesale prospects, and top opportunities by target state.

SQLite storage is written to `outputs/leads.sqlite` by default.

## Lead Fields

- `business_name`
- `clinic_type`
- `state`
- `city`
- `website`
- `phone`
- `public_email`
- `contact_page`
- `owner_name`
- `medical_director_name`
- `services_offered`
- `weight_loss_program`
- `TRT_program`
- `peptide_program`
- `GLP1_program`
- `HRT_program`
- `IV_therapy_program`
- `telehealth`
- `multiple_locations`
- `estimated_size`
- `wholesale_fit_score`
- `outreach_priority`
- `source_urls`
- `status`
- `wholesale_probability`
- `why_good_wholesale_candidate`
- `suggested_product_lines`
- `estimated_monthly_opportunity`
- `outreach_angle`
- `first_contact_recommendation`

## Scoring

`wholesale_fit_score` is a 100-point score:

- Offers GLP-1 services: 20
- Offers hormone optimization: 15
- Offers TRT: 15
- Offers peptide therapy: 15
- Multiple locations: 10
- Active marketing presence: 10
- Dedicated weight loss program: 10
- Direct owner, medical, or public business contact available: 5

`wholesale_probability` is a separate 0-100 estimate based on injectable programs, GLP-1 programs, TRT services, wellness memberships, multiple practitioners, multiple locations, dedicated medical staff, and peptide references.

## Exclusions

The scorer excludes hospitals, large health systems, urgent care chains, pharmacies, veterinary clinics, dental offices, and chiropractors unless the public text actively markets GLP-1 or hormone services.

## Tests

```powershell
pytest
```

Tests are designed to pass without external API keys or network access.
