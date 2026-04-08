"""Report generation from run data."""

import json
from pathlib import Path

from .db import RunDB


def generate_reports(run_db: RunDB) -> Path:
    """Generate JSON and markdown reports. Returns path to the markdown report."""
    data = run_db.finalize()
    run_dir = run_db.run_dir

    # JSON report
    with open(run_dir / "report.json", "w") as f:
        json.dump(data, f, indent=2)

    # Markdown report
    actions = data["actions"]
    findings = data["findings"]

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
        "",
        "## Action Timeline",
        "",
    ]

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
