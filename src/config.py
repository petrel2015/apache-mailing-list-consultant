"""Load project configuration from lists.yaml.

``lists.yaml`` registers the Apache mailing lists this skill knows about.
Each entry tells the pipeline how to download (list name + domain) and how to
classify (proposal keywords) that project's mail. Users can add their own
projects by appending to the file - no code change needed.
"""

from pathlib import Path

import yaml


class ProjectNotFound(KeyError):
    """Raised when a project key is not in lists.yaml."""


def load_project(project_key: str, config_path: Path | None = None) -> dict:
    """Look up one project's configuration by its key in lists.yaml.

    Args:
        project_key: Key under ``projects:``, e.g. ``"spark"`` or ``"kafka"``.
        config_path: Path to lists.yaml. Defaults to ``lists.yaml`` next to the
            repo root (auto-detected relative to this file).

    Returns:
        A dict with at least these keys::

            {
              "domain": "spark.apache.org",
              "list": "dev",
              "display_name": "Apache Spark",
              "proposal_keywords": ["SPIP"],
              "extra_filter_subjects": []  # optional
            }

    Raises:
        ProjectNotFound: if ``project_key`` is not in the config.
        FileNotFoundError: if lists.yaml is missing.
    """
    if config_path is None:
        # src/config.py -> repo_root/lists.yaml
        config_path = Path(__file__).resolve().parent.parent / "lists.yaml"

    with open(config_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    projects = data.get("projects", {}) if data else {}
    if project_key not in projects:
        available = ", ".join(sorted(projects.keys())) or "(none)"
        raise ProjectNotFound(
            f"Project {project_key!r} not found in {config_path}. "
            f"Available: {available}"
        )

    project = projects[project_key]
    # Fill defaults so downstream code never has to guess.
    project.setdefault("proposal_keywords", [])
    project.setdefault("extra_filter_subjects", [])
    project.setdefault("display_name", project_key)
    return project


def list_projects(config_path: Path | None = None) -> dict[str, dict]:
    """Return the full ``projects`` mapping from lists.yaml (for --help / docs)."""
    if config_path is None:
        config_path = Path(__file__).resolve().parent.parent / "lists.yaml"
    with open(config_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return (data or {}).get("projects", {})
