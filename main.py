"""CLI entry: fetch + parse + filter + classify an Apache mailing-list mbox.

This runs the deterministic Phase 0-2 of the pipeline (download, thread,
filter, bucket). Phases 3-4 (summarize + compose) are LLM-driven and are
performed by the ``apache-mailing-list-consultant`` skill.

Usage:
    python3 main.py --list spark --month 2025-10
    python3 main.py --list kafka --month 2026-5 --format html

The ``--list`` key must exist in lists.yaml. Run ``--show-projects`` to see the
list of available projects.
"""

import json
import sys
from pathlib import Path

import click
from rich import print
from rich.table import Table

from src.config import load_project, list_projects, ProjectNotFound
from src.fetch_mbox import fetch_mbox
from src.mbox_parser import parse_mbox_to_threads
from src.topic_filter import filter_threads
from src.classify_tool import classify_threads


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.option(
    "--list",
    "project_key",
    default=None,
    help="Project key in lists.yaml (e.g. spark, kafka, flink). Required to run.",
)
@click.option(
    "--month",
    "year_month",
    default=None,
    help="Month to download, YYYY-M or YYYY-MM (e.g. 2026-5, 2025-10).",
)
@click.option(
    "--mbox",
    "mbox_path",
    type=click.Path(exists=True, file_okay=True, dir_okay=False, readable=True),
    default=None,
    help="Skip Phase 0 (download) and parse an existing .mbox file instead.",
)
@click.option(
    "--output-dir",
    "output_base",
    type=click.Path(file_okay=False, dir_okay=True, writable=True),
    default="output",
    show_default=True,
    help="Base directory for step1-3 JSON artifacts.",
)
@click.option(
    "--format",
    "fmt",
    type=click.Choice(["md", "html", "both"]),
    default="md",
    show_default=True,
    help="Hint passed to the skill for the final report format (md / html / both).",
)
@click.option(
    "--show-projects",
    "show_projects",
    is_flag=True,
    default=False,
    help="Print the projects configured in lists.yaml and exit.",
)
def main(project_key, year_month, mbox_path, output_base, fmt, show_projects):
    """Download + parse + filter + classify an Apache mailing-list archive."""
    # --- Handle --show-projects (no run) -----------------------------------
    if show_projects:
        _print_projects()
        return

    # --- Validate args -----------------------------------------------------
    # We need either --mbox or both --list and --month.
    if mbox_path is None and (project_key is None or year_month is None):
        print(
            "[bold red]Missing arguments.[/bold red] Provide either:\n"
            "  --list <project> --month <YYYY-M>   (download + process)\n"
            "  --mbox <path>                       (process an existing file)\n"
            "Or run --show-projects to see what's configured."
        )
        sys.exit(2)

    # --- Load project config (needed for both paths: filename + classifier) -
    project = None
    if project_key is not None:
        try:
            project = load_project(project_key)
        except ProjectNotFound as e:
            print(f"[bold red]Error:[/bold red] {e}")
            sys.exit(2)

    # --- Phase 0 (optional): download --------------------------------------
    if mbox_path is None:
        # project and year_month are guaranteed non-None here.
        mbox_path = fetch_mbox(
            list_name=project["list"],
            domain=project["domain"],
            year_month=year_month,
        )
    else:
        print(f"Using local mbox: {mbox_path}")

    # --- Phase 1: parse + filter -------------------------------------------
    print(f"Processing mbox file: {mbox_path}")
    threads = parse_mbox_to_threads(mbox_path)
    print(f"Found {len(threads)} conversation threads.")

    if not threads:
        print("No threads found. Exiting.")
        return

    # Extract YYYY-MM from the first thread to name the output folder.
    try:
        first_date = threads[0].get("start_date")
        date_folder = first_date[:7]  # e.g. "2025-10-31T..." -> "2025-10"
    except Exception:
        date_folder = "unknown_date"

    # Scope the output by project key so different projects in the same month
    # don't overwrite each other (e.g. spark/2025-10 vs kafka/2025-10).
    # Falls back to "_local" when --mbox is used without --list.
    project_slug = project_key or "_local"
    target_dir = Path(output_base) / project_slug / date_folder
    target_dir.mkdir(parents=True, exist_ok=True)

    # step1: full threads
    full_output = target_dir / "step1_threads.json"
    with open(full_output, "w", encoding="utf-8") as f:
        json.dump(threads, f, indent=2, ensure_ascii=False)
    print(f"Saved full threads to: {full_output}")

    # step2: filtered threads
    filtered = filter_threads(threads)
    filtered_output = target_dir / "step2_threads_filtered.json"
    with open(filtered_output, "w", encoding="utf-8") as f:
        json.dump(filtered, f, indent=2, ensure_ascii=False)
    print(
        click.style(
            f"Successfully saved filtered JSON to: {filtered_output}", fg="green"
        )
    )

    # --- Phase 2: classify -------------------------------------------------
    proposal_keywords = project["proposal_keywords"] if project else []
    classified_output = target_dir / "step3_threads_classified.json"
    counts = classify_threads(
        str(filtered_output),
        str(classified_output),
        proposal_keywords=proposal_keywords,
    )

    # --- Hand off to the skill for Phases 3-4 ------------------------------
    display_name = project["display_name"] if project else (project_key or "the project")
    print()
    print("[bold cyan]── Deterministic pipeline complete (Phases 0-2) ──[/bold cyan]")
    print(f"Project : {display_name}")
    print(f"Month   : {date_folder}")
    print(f"Output  : {target_dir}/")
    print(
        f"Buckets : release={counts['release']}  proposal={counts['proposal']}  "
        f"discuss={counts['discuss']}  others={counts['others']}"
    )
    print()
    print(
        "[bold]Next:[/bold] hand these artifacts to the "
        "[bold]apache-mailing-list-consultant[/bold] skill for Phases 3-4 "
        f"(summarize + compose). Format hint: {fmt}"
    )


def _print_projects():
    """Pretty-print the projects table from lists.yaml."""
    projects = list_projects()
    if not projects:
        print("[yellow]No projects configured in lists.yaml.[/yellow]")
        return

    table = Table(title="Projects in lists.yaml", show_lines=False)
    table.add_column("Key", style="bold cyan")
    table.add_column("Display name")
    table.add_column("List@Domain")
    table.add_column("Proposal keywords", style="dim")

    for key, cfg in sorted(projects.items()):
        domain = cfg.get("domain", "?")
        lst = cfg.get("list", "?")
        kws = ", ".join(cfg.get("proposal_keywords", [])) or "-"
        table.add_row(key, cfg.get("display_name", key), f"{lst}@{domain}", kws)

    print(table)


if __name__ == "__main__":
    main()
