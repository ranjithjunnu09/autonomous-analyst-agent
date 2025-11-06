🧠 Autonomous Analyst Agent

An Agentic AI system powered by Gemini 2.5 Flash, LangGraph, and FastAPI that autonomously transforms raw SQL data into actionable business insights — generating reports and posting summaries directly to Slack.

⚙️ Features

✅ Autonomous Workflow

Automatically plans, executes, and critiques data analysis steps.

Converts business questions into SQL queries using Gemini AI.

✅ Data-to-Decision Pipeline

Fetches and analyzes data from PostgreSQL using SQLAlchemy.

Generates clean Markdown reports summarizing insights.

Shares visual charts & summaries directly to Slack channels.

✅ Agentic Architecture

Uses LangGraph to model the “Plan → Execute → Critic” loop.

Each node acts as a semi-autonomous decision-making unit.

✅ Custom Query Interface

/ask-sql endpoint for manual SQL queries.

/run endpoint for natural language business goals.

🧩 Tech Stack
Component	Technology
Language Model	Google Gemini 2.5 Flash (via langchain-google-genai)
Agent Framework	LangGraph
Backend Framework	FastAPI
Database	PostgreSQL (via SQLAlchemy)
Automation & Notifications	Slack Webhooks
Visualization	Matplotlib
Environment Management	python-dotenv
🧱 Project Structure
autonomous-analyst-agent/
│
├── app/
│   ├── main.py              # All routes & agent workflow
│   └── tools/
│       ├── db.py            # PostgreSQL integration
│       ├── slack.py         # Slack + chart posting
│       └── docs.py          # Markdown report generator
│
├── artifacts/               # Auto-generated reports & charts
├── .env.example             # Example environment file (safe)
├── requirements.txt
└── run.sh                   # Start script (optional)

🚀 Getting Started
1️⃣ Clone the repository
git clone https://github.com/ranjithjunnu09/autonomous-analyst-agent.git
cd autonomous-analyst-agent

2️⃣ Create a virtual environment
python -m venv venv
venv\Scripts\activate   # (Windows)
# or
source venv/bin/activate  # (Mac/Linux)

3️⃣ Install dependencies
pip install -r requirements.txt

4️⃣ Create a .env file
GOOGLE_API_KEY=your_gemini_api_key
DB_URL=postgresql+psycopg2://user:password@localhost:5432/analytics
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/XXX/YYY/ZZZ

5️⃣ Run the server
uvicorn app.main:app --reload --port 8000


Visit → http://127.0.0.1:8000

Test API endpoints:

GET /health → System check

POST /run → Ask a goal (e.g., “Find top 10 products by revenue”)

POST /ask-sql → Run a manual SQL query

📊 Example Output

Markdown report saved to /artifacts/analysis_report_YYYYMMDD_HHMMSS.md

Slack message (with chart):

📊 AI Analyst Report Summary
🎯 Goal: Find top 10 products by total revenue
📈 Data Samples: 10
✅ Report ready with visualization

🧠 Architecture Diagram
 ┌────────────┐     ┌────────────┐     ┌────────────┐
 │   PLAN     │──▶──│  EXECUTE   │──▶──│   CRITIC   │
 └────────────┘     └────────────┘     └────────────┘
        │                   │                  │
        ▼                   ▼                  ▼
    Gemini AI          SQLAlchemy DB      Slack + Reports

🧰 Future Enhancements

Add natural language feedback loop (self-correction).

Integrate vector database (Chroma/FAISS) for context memory.

Extend to email and dashboard delivery.

👤 Author

Ranjith J.
💡 Passionate about AI, LangChain, and agentic automation.
🔗 GitHub

🛡️ License

This project is licensed under the MIT License — feel free to fork, improve, and build upon it.
