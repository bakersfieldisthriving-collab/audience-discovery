from __future__ import annotations

import argparse
from itertools import islice

from physician_network_discovery.ai.classify import LeadClassifier
from physician_network_discovery.config import load_app_config
from physician_network_discovery.crawl.fetcher import PageFetcher
from physician_network_discovery.export.csv_exporter import CSVExporter, high_priority_filter
from physician_network_discovery.email_verification import ZeroBounceVerifier, apply_verification
from physician_network_discovery.models import PageContent, SearchResult
from physician_network_discovery.search.mock_provider import MockSearchProvider
from physician_network_discovery.search.query_plan import build_query_plan
from physician_network_discovery.search.serpapi_provider import SerpAPIProvider
from physician_network_discovery.search.youtube_provider import YouTubeProvider
from physician_network_discovery.storage.db import LeadStore
from physician_network_discovery.suppression import apply_suppression, load_suppressed_emails


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compliant public physician network wholesale prospect discovery")
    parser.add_argument("--category", help="Category key to run. Defaults to all categories.")
    parser.add_argument("--limit", type=int, default=10, help="Maximum search results to process.")
    parser.add_argument(
        "--per-query-limit",
        type=int,
        default=10,
        help="Maximum results accepted from one query before rotating to the next market.",
    )
    parser.add_argument(
        "--production-queries",
        action="store_true",
        help="Expand state categories into balanced city and high-intent service searches.",
    )
    parser.add_argument(
        "--query-offset",
        type=int,
        default=0,
        help="Rotate each state's production query plan to discover a fresh weekly cohort.",
    )
    parser.add_argument(
        "--upload-batch-size",
        type=int,
        help="Cap verified_upload_ready.csv to this many new, not-yet-uploaded leads.",
    )
    parser.add_argument(
        "--mark-uploaded-from",
        help="After a confirmed app import, mark addresses from this CSV as uploaded.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Use deterministic mock results and avoid live fetching.")
    parser.add_argument("--export-only", action="store_true", help="Export existing SQLite leads without searching.")
    parser.add_argument("--db-path", default="outputs/leads.sqlite", help="SQLite database path.")
    parser.add_argument("--output-dir", default="outputs", help="CSV output directory.")
    parser.add_argument(
        "--verify-emails",
        action="store_true",
        help="Verify public emails with ZeroBounce before producing the upload-ready export.",
    )
    parser.add_argument(
        "--suppression-file",
        help="CSV or newline-delimited list of bounced or manually suppressed email addresses.",
    )
    parser.add_argument(
        "--provider",
        choices=["mock", "serpapi", "youtube"],
        default="mock",
        help="Search provider. SerpAPI uses Google search; YouTube is a non-scraping API skeleton.",
    )
    return parser


def _iter_search_results(
    provider,
    categories,
    limit: int,
    *,
    per_query_limit: int = 10,
    production_queries: bool = False,
    query_offset: int = 0,
):
    remaining = limit
    seen_urls: set[str] = set()
    seen_domains: set[str] = set()
    plan = build_query_plan(categories, expand_markets=production_queries, offset=query_offset)
    for task in plan:
        if remaining <= 0:
            break
        query_limit = min(max(1, per_query_limit), remaining)
        for result in provider.search(task.query, task.category, query_limit):
            normalized_url = result.url.rstrip("/")
            if normalized_url in seen_urls or result.domain in seen_domains:
                continue
            seen_urls.add(normalized_url)
            seen_domains.add(result.domain)
            yield result
            remaining -= 1
            if remaining <= 0:
                break


def _page_from_search_result(result: SearchResult) -> PageContent:
    return PageContent(
        url=result.url,
        title=result.title,
        meta_description=result.snippet,
        text=result.snippet,
        links=[],
    )


def run(args: argparse.Namespace) -> dict[str, int]:
    config = load_app_config()
    store = LeadStore(args.db_path)
    try:
        if not args.export_only:
            if args.category:
                if args.category not in config.categories:
                    raise SystemExit(f"Unknown category '{args.category}'. Available: {', '.join(config.categories)}")
                categories = [config.categories[args.category]]
            else:
                categories = list(config.categories.values())

            if args.provider == "youtube":
                provider = YouTubeProvider()
            elif args.provider == "serpapi":
                provider = SerpAPIProvider()
            else:
                provider = MockSearchProvider()
            fetcher = PageFetcher(rate_limit_seconds=1.0)
            classifier = LeadClassifier(config.scoring_weights)

            results = _iter_search_results(
                provider,
                categories,
                args.limit,
                per_query_limit=args.per_query_limit,
                production_queries=args.production_queries,
                query_offset=args.query_offset,
            )
            for result in islice(results, args.limit):
                page = _page_from_search_result(result)
                if not args.dry_run:
                    fetched = fetcher.fetch_site(result.url, max_pages=3)
                    if fetched.ok:
                        page = fetched.page
                lead = classifier.classify(result, page)
                store.upsert_lead(lead)

        leads = store.list_leads()
        marked_uploaded = 0
        if args.mark_uploaded_from:
            marked_uploaded = store.mark_status_by_emails(
                load_suppressed_emails(args.mark_uploaded_from),
                "uploaded",
            )
            leads = store.list_leads()
        if args.suppression_file:
            apply_suppression(leads, load_suppressed_emails(args.suppression_file))
            for lead in leads:
                if lead.email_suppressed == "yes":
                    store.upsert_lead(lead)
            leads = store.list_leads()
        if args.verify_emails:
            verifier = ZeroBounceVerifier()
            for lead in leads:
                if (
                    not high_priority_filter(lead)
                    or lead.public_email == "unknown"
                    or lead.email_suppressed == "yes"
                    or lead.email_verification_status not in {"unverified", "unknown"}
                ):
                    continue
                apply_verification(lead, verifier.verify(lead.public_email))
                store.upsert_lead(lead)
            leads = store.list_leads()
        counts = CSVExporter(args.output_dir, upload_batch_size=args.upload_batch_size).export_all(leads)
        counts["total_leads"] = len(leads)
        counts["marked_uploaded"] = marked_uploaded
        return counts
    finally:
        store.close()


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    counts = run(args)
    print(
        "Physician Network Discovery complete: "
        f"{counts['total_leads']} stored, "
        f"{counts['raw']} raw exported, "
        f"{counts['scored']} scored exported, "
        f"{counts['high_priority']} high priority wholesale prospects, "
        f"{counts['verified_upload_ready']} verified and upload-ready, "
        f"{counts['pnl_app_import']} mapped for PNL app import, "
        f"{counts['marked_uploaded']} marked uploaded."
    )


if __name__ == "__main__":
    main()
