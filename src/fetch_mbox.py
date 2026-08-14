"""Fetch an Apache mailing-list mbox archive from Apache Pony Mail.

Apache mailing lists are archived by Pony Mail (Foal). The "Download as mbox"
button on https://lists.apache.org/list?<list>@<domain>:YYYY-M simply calls the
backend API:

    https://lists.apache.org/api/mbox.lua?list=<list>&domain=<domain>&d=YYYY-M

This module hits that API directly - no browser, no Selenium. Standard library
only, so it works in the same venv as the rest of the project. Unlike the Spark
project, ``list`` and ``domain`` are parameters, so the same code works for any
Apache project (Spark, Kafka, Flink, Hadoop, Iceberg, Hudi, ...).
"""

import sys
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

from rich import print

PONYMAIL_API = "https://lists.apache.org/api/mbox.lua"


def fetch_mbox(
    list_name: str,
    domain: str,
    year_month: str,
    output_dir: Path = Path("input"),
) -> Path:
    """Download an Apache mailing-list mbox for a given month.

    Args:
        list_name: Mailing-list short name, e.g. ``"dev"`` or ``"user"``.
        domain: Apache domain, e.g. ``"spark.apache.org"`` or
            ``"kafka.apache.org"``.
        year_month: Month identifier like ``"2026-7"`` or ``"2025-10"``.
            Matches the Pony Mail URL convention (no zero-padding required).
        output_dir: Directory to save the .mbox file. Created if missing.

    Returns:
        The path to the downloaded .mbox file.

    Raises:
        ValueError: if year_month doesn't look like YYYY-M or YYYY-MM.
        SystemExit: on HTTP/network error (prints a message then exits).
    """
    # Validate the input loosely - accept "2026-7" and "2025-10".
    parts = year_month.split("-")
    if len(parts) != 2 or not (parts[0].isdigit() and parts[1].isdigit()):
        raise ValueError(
            f"Invalid month {year_month!r}, expected YYYY-M or YYYY-MM (e.g. '2026-7')"
        )

    params = urlencode(
        {"list": list_name, "domain": domain, "d": year_month}
    )
    url = f"{PONYMAIL_API}?{params}"

    output_dir.mkdir(parents=True, exist_ok=True)
    # Normalize the domain for the filename: spark.apache.org -> spark_apache_org
    domain_slug = domain.replace(".", "_")
    filename = f"{list_name}_{domain_slug}_{year_month}.mbox"
    dest = output_dir / filename

    print(
        f"Downloading mbox for [bold]{list_name}@{domain}[/bold] "
        f"{year_month} from Apache Pony Mail..."
    )
    req = Request(url, headers={"User-Agent": "apache-mailing-list-consultant/1.0"})
    try:
        with urlopen(req, timeout=60) as resp:
            data = resp.read()
    except HTTPError as e:
        print(f"[bold red]HTTP error {e.code}[/bold red]: {e.reason}")
        print(f"  URL: {url}")
        sys.exit(1)
    except URLError as e:
        print(f"[bold red]Network error[/bold red]: {e.reason}")
        sys.exit(1)

    dest.write_bytes(data)

    # Sanity check: a valid mbox starts with a "From " line.
    if not data.startswith(b"From "):
        print(
            f"[bold yellow]Warning[/bold yellow]: {dest} does not start with a "
            "'From ' line - the download may not be a valid mbox, or the list "
            "had no traffic that month."
        )

    msg_count = data.count(b"\nFrom ")
    print(
        f"[bold green]Saved[/bold green] {dest} "
        f"({len(data):,} bytes, ~{msg_count} messages)"
    )
    return dest


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python -m src.fetch_mbox <list> <domain> <YYYY-M>")
        print("  e.g. python -m src.fetch_mbox dev spark.apache.org 2026-7")
        sys.exit(1)
    fetch_mbox(sys.argv[1], sys.argv[2], sys.argv[3])
