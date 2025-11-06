import os
import datetime
from typing import List, Dict, Any

def write_markdown_report(title: str, goal: str, evidences: List[Dict[str, Any]]) -> str:
    """Create a Markdown report summarizing analysis."""
    os.makedirs("artifacts", exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    path = f"artifacts/{title}_{ts}.md"

    lines = [f"# {title}", f"_Generated: {ts}_", "", f"**Goal:** {goal}", ""]

    for i, e in enumerate(evidences, start=1):
        step = e.get("step", {})
        result = e.get("result", {})
        lines.append(f"## Step {i}: {step.get('instruction','(unknown)')}")
        lines.append(f"- Rows: {result.get('rows', 0)}")
        lines.append(f"- Columns: {', '.join(result.get('columns', []))}")

        sample = e.get("sample", [])
        if sample:
            lines.append("\nSample (up to 5 rows):")
            cols = result.get("columns", [])
            if cols:
                lines.append("| " + " | ".join(cols) + " |")
                lines.append("| " + " | ".join(['---'] * len(cols)) + " |")
                for row in sample:
                    lines.append("| " + " | ".join(str(row.get(c, "")) for c in cols) + " |")

        lines.append("")

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return path
