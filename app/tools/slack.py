import os
import httpx
import matplotlib.pyplot as plt
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()
SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL")

def generate_chart(data, title="Top Products by Revenue"):
    """Generate and save a bar chart image from SQL results."""
    if not data or not isinstance(data, list):
        print("⚠️ No data to plot.")
        return None

    try:
        product_names = [d.get("product_name", "Unknown") for d in data]
        revenues = [d.get("total_revenue", d.get("revenue", 0)) for d in data]

        plt.figure(figsize=(10, 5))
        plt.barh(product_names[::-1], revenues[::-1])
        plt.title(title)
        plt.xlabel("Revenue")
        plt.tight_layout()

        os.makedirs("artifacts", exist_ok=True)
        chart_path = f"artifacts/top_products_chart_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        plt.savefig(chart_path)
        plt.close()
        print(f"📊 Chart saved to {chart_path}")
        return chart_path
    except Exception as e:
        print(f"⚠️ Failed to generate chart: {e}")
        return None


def post_to_slack(summary: str, goal: str = None, report_path: str = None,
                  evidence_count: int = 0, chart_data=None):
    """
    Post a detailed analysis summary and optional chart to Slack.
    """
    if not SLACK_WEBHOOK_URL:
        print("⚠️ Slack webhook not configured.")
        return

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    text = f"*📊 AI Analyst Report Summary* — {timestamp}\n"
    if goal:
        text += f"*🎯 Goal:* {goal}\n"
    text += f"*🧩 Findings:* {summary}\n"
    text += f"*📈 Data Samples Analyzed:* {evidence_count}\n"
    if report_path:
        text += f"*📄 Report File:* `{report_path}`\n"

    # Try generating chart (if data is provided)
    chart_path = None
    if chart_data:
        chart_path = generate_chart(chart_data)
    
    try:
        with httpx.Client(timeout=30) as client:
            # Send text summary
            client.post(SLACK_WEBHOOK_URL, json={"text": text})

            # Send chart image (if created)
            if chart_path and os.path.exists(chart_path):
                with open(chart_path, "rb") as f:
                    resp = client.post(
                        SLACK_WEBHOOK_URL,
                        files={"file": f},
                        data={"filename": os.path.basename(chart_path)},
                    )
                    resp.raise_for_status()
        print(f"✅ Slack notification sent: {timestamp}")
    except Exception as e:
        print(f"⚠️ Slack post failed: {e}")
