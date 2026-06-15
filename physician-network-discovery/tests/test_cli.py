from pathlib import Path

from physician_network_discovery.main import build_parser, run


def test_cli_dry_run_exports_requested_files(tmp_path: Path) -> None:
    output_dir = tmp_path / "outputs"
    db_path = tmp_path / "leads.sqlite"
    args = build_parser().parse_args(
        ["--dry-run", "--limit", "3", "--db-path", str(db_path), "--output-dir", str(output_dir)]
    )

    counts = run(args)

    assert counts["total_leads"] == 3
    assert (output_dir / "leads_raw.csv").exists()
    assert (output_dir / "leads_scored.csv").exists()
    assert (output_dir / "high_priority_wholesale.csv").exists()
    assert (output_dir / "summary_report.md").exists()
