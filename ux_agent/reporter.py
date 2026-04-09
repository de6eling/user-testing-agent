"""Report generation from run data."""

import json
from pathlib import Path

from .db import RunDB


# Structured schema for findings — enables downstream tooling, dashboards, diffing
FINDING_SCHEMA = {
    "type": "object",
    "required": ["finding_type", "severity", "description", "step_number"],
    "properties": {
        "finding_type": {
            "type": "string",
            "enum": ["confusion", "jargon", "missing-affordance", "misleading-ui", "dead-end"],
        },
        "severity": {
            "type": "string",
            "enum": ["critical", "warning", "suggestion"],
        },
        "description": {"type": "string"},
        "step_number": {"type": "integer"},
        "element_selector": {"type": "string"},
        "screenshot_path": {"type": "string"},
        "category": {
            "type": "string",
            "enum": ["navigation", "labeling", "feedback", "layout", "accessibility", "other"],
        },
    },
}

REPORT_SCHEMA = {
    "type": "object",
    "required": ["run_id", "persona", "task", "outcome", "findings", "actions", "metrics"],
    "properties": {
        "run_id": {"type": "string"},
        "persona": {"type": "string"},
        "task": {"type": "string"},
        "start_url": {"type": "string"},
        "outcome": {"type": "string", "enum": ["completed", "abandoned"]},
        "started_at": {"type": "string", "format": "date-time"},
        "finished_at": {"type": "string", "format": "date-time"},
        "metrics": {
            "type": "object",
            "properties": {
                "total_steps": {"type": "integer"},
                "total_clicks": {"type": "integer"},
                "patience_budget": {"type": "integer"},
                "patience_remaining": {"type": "integer"},
                "patience_used_pct": {"type": "number"},
                "findings_count": {"type": "integer"},
                "findings_by_severity": {
                    "type": "object",
                    "properties": {
                        "critical": {"type": "integer"},
                        "warning": {"type": "integer"},
                        "suggestion": {"type": "integer"},
                    },
                },
                "findings_by_type": {"type": "object"},
            },
        },
        "findings": {"type": "array", "items": FINDING_SCHEMA},
        "actions": {"type": "array"},
    },
}


def _count_by_key(items: list[dict], key: str) -> dict[str, int]:
    """Count occurrences of each value for a given key."""
    counts: dict[str, int] = {}
    for item in items:
        val = item.get(key, "unknown")
        counts[val] = counts.get(val, 0) + 1
    return counts


def generate_reports(run_db: RunDB) -> Path:
    """Generate JSON and markdown reports. Returns path to the markdown report."""
    data = run_db.finalize()
    run_dir = run_db.run_dir
    findings = data["findings"]
    actions = data["actions"]

    # Build structured report with metrics
    structured_report = {
        "run_id": data["run_id"],
        "persona": data["persona"],
        "task": data["task"],
        "start_url": data["start_url"],
        "outcome": data["outcome"],
        "started_at": data["started_at"],
        "finished_at": data["finished_at"],
        "metrics": {
            "total_steps": data["total_steps"],
            "total_clicks": data["total_clicks"],
            "patience_budget": data["patience_budget"],
            "patience_remaining": data["patience_remaining"],
            "patience_used_pct": data["patience_used_pct"],
            "findings_count": data["findings_count"],
            "findings_by_severity": _count_by_key(findings, "severity"),
            "findings_by_type": _count_by_key(findings, "finding_type"),
        },
        "findings": findings,
        "actions": actions,
    }

    # JSON report (structured)
    with open(run_dir / "report.json", "w") as f:
        json.dump(structured_report, f, indent=2)

    # Write schema alongside for downstream consumers
    with open(run_dir / "report.schema.json", "w") as f:
        json.dump(REPORT_SCHEMA, f, indent=2)

    # Markdown report
    sev_counts = structured_report["metrics"]["findings_by_severity"]
    type_counts = structured_report["metrics"]["findings_by_type"]

    md = [
        "# Usability Test Report",
        "",
        f"**Run ID:** {data['run_id']}",
        f"**Persona:** {data['persona']}",
        f"**Task:** {data['task']}",
        f"**Start URL:** {data['start_url']}",
        f"**Outcome:** {data['outcome']}",
        f"**Started:** {data['started_at']}",
        f"**Finished:** {data['finished_at']}",
        "",
        "## Metrics",
        "",
        "| Metric | Value |",
        "|--------|-------|",
        f"| Total Steps | {data['total_steps']} |",
        f"| Total Clicks | {data['total_clicks']} |",
        f"| Patience Budget | {data['patience_budget']} |",
        f"| Patience Remaining | {data['patience_remaining']} |",
        f"| Patience Used | {data['patience_used_pct']}% |",
        f"| Findings | {data['findings_count']} |",
    ]

    if sev_counts:
        md.append("")
        md.append("### Findings by Severity")
        md.append("")
        for sev in ("critical", "warning", "suggestion"):
            count = sev_counts.get(sev, 0)
            if count:
                md.append(f"- **{sev}**: {count}")

    if type_counts:
        md.append("")
        md.append("### Findings by Type")
        md.append("")
        for ftype, count in sorted(type_counts.items()):
            md.append(f"- **{ftype}**: {count}")

    md.extend(["", "## Action Timeline", ""])

    for a in actions:
        reasoning = (a.get("reasoning") or "")[:300]
        md.append(f"### Step {a['step_number']}: {a['action_type']}")
        md.append("")
        if reasoning:
            md.append(f"> {reasoning}")
            md.append("")
        if a.get("screenshot_path"):
            md.append(f"![Step {a['step_number']}]({a['screenshot_path']})")
            md.append("")

    if findings:
        md.append("## Usability Findings")
        md.append("")
        for f_item in findings:
            md.append(
                f"- **[{f_item['severity']}]** {f_item['finding_type']}: "
                f"{f_item['description']}"
            )
        md.append("")

    report_path = run_dir / "report.md"
    with open(report_path, "w") as f:
        f.write("\n".join(md))

    return report_path
