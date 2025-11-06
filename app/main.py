import os, json, re, datetime, traceback
from typing import List, Dict, Any
import pandas as pd
from fastapi import FastAPI, HTTPException, Body, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError, OperationalError, ProgrammingError
from langgraph.graph import StateGraph, END
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage
from dotenv import load_dotenv

# Import custom tools
from app.tools.db import run_sql
from app.tools.slack import post_to_slack
from app.tools.docs import write_markdown_report

# --------------------------------------------------
# 🌍 Environment Setup
# --------------------------------------------------
load_dotenv()
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "").strip()
DB_URL = os.getenv("DB_URL", "").strip()
SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "").strip()

if not DB_URL:
    raise RuntimeError("DB_URL is not set. Please add it to your .env file.")

# --------------------------------------------------
# 🧠 Initialize Model + Database
# --------------------------------------------------
engine = create_engine(DB_URL, pool_pre_ping=True)
llm = None
if GOOGLE_API_KEY:
    llm = ChatGoogleGenerativeAI(
        model="gemini-2.5-flash",
        temperature=0.3,
        google_api_key=GOOGLE_API_KEY
    )

app = FastAPI(title="Autonomous Data-to-Decision Analyst Agent (Gemini 2.5 Flash)")

# --------------------------------------------------
# 🧩 Data Models
# --------------------------------------------------
class AgentState(BaseModel):
    user_goal: str
    plan: List[Dict[str, Any]] = Field(default_factory=list)
    evidence: List[Dict[str, Any]] = Field(default_factory=list)
    artifacts: Dict[str, str] = Field(default_factory=dict)
    risks: List[str] = Field(default_factory=list)
    done: bool = False


class GoalRequest(BaseModel):
    goal: str = Field(..., description="Business goal or question to analyze")


# --------------------------------------------------
# 🧠 Helper Functions
# --------------------------------------------------
def extract_json_block(text_block: str) -> str:
    """Extract valid JSON array/object from LLM output."""
    m = re.search(r"(\[\s*[\s\S]*\])", text_block)
    if m:
        return m.group(1)
    m2 = re.search(r"(\{\s*[\s\S]*\})", text_block)
    if m2:
        return "[" + m2.group(1) + "]"
    raise ValueError("No JSON found in LLM output.")


def fallback_plan(user_goal: str) -> List[Dict[str, Any]]:
    """Fallback plan if LLM fails."""
    return [
        {
            "tool": "SQL",
            "instruction": "Find top 10 products by total revenue overall",
            "args": {
                "query": """
                SELECT p.product_name, SUM(oi.order_item_subtotal) AS total_revenue
                FROM order_items oi
                JOIN products p ON oi.order_item_product_id = p.product_id
                GROUP BY p.product_id, p.product_name
                ORDER BY total_revenue DESC
                LIMIT 10;
                """
            }
        },
        {"tool": "REPORT", "instruction": "Generate Markdown report"},
        {"tool": "SLACK", "instruction": "Send summary with chart to Slack", "args": {"text": "Top 10 products report ready ✅"}}
    ]


def log_step(message: str, status: str = "info"):
    """Utility for colored terminal logs."""
    colors = {"info": "\033[94m", "success": "\033[92m", "warn": "\033[93m", "error": "\033[91m"}
    print(f"{colors.get(status, '')}[{status.upper()}] {message}\033[0m")


# --------------------------------------------------
# 🧩 LangGraph Nodes
# --------------------------------------------------
def plan_node(state: AgentState) -> AgentState:
    """Step 1: Plan generation."""
    if not llm:
        state.risks.append("GOOGLE_API_KEY not set. Using fallback plan.")
        state.plan = fallback_plan(state.user_goal)
        return state

    prompt = f"""
You are an expert retail data analyst.

Database schema:
- customers(customer_id, customer_fname, customer_lname, customer_city, customer_state)
- orders(order_id, order_date, order_customer_id, order_status)
- order_items(order_item_id, order_item_order_id, order_item_product_id, order_item_subtotal)
- products(product_id, product_category_id, product_name, product_price)
- categories(category_id, category_department_id, category_name)
- departments(department_id, department_name)

Goal: {state.user_goal}

Return ONLY a JSON array of 3–5 steps.
Each step MUST include:
- tool: one of ["SQL","REPORT","SLACK"]
- instruction: short explanation
- args: for SQL {{"query": "..."}} or SLACK {{"text": "..."}}.
"""

    try:
        log_step("🧠 Generating plan using Gemini...", "info")
        raw = llm.invoke([HumanMessage(content=prompt)]).content
        json_text = extract_json_block(raw)
        plan = json.loads(json_text)
        state.plan = plan
        log_step("✅ Plan created successfully.", "success")
    except Exception as e:
        state.risks.append(f"Plan generation failed: {e}. Using fallback.")
        state.plan = fallback_plan(state.user_goal)
    return state


def execute_node(state: AgentState) -> AgentState:
    """Step 2: Execute plan actions."""
    for step in state.plan:
        tool = (step.get("tool") or "").upper()
        try:
            if tool == "SQL":
                log_step(f"Running SQL: {step.get('instruction')}", "info")
                q = step.get("args", {}).get("query", "")
                result = run_sql(q)
                state.evidence.append({
                    "step": step,
                    "result": {"rows": result["rows"], "columns": result["columns"]},
                    "sample": result["sample"]
                })
                log_step("✅ SQL executed successfully.", "success")

            elif tool == "REPORT":
                log_step("Generating markdown report...", "info")
                path = write_markdown_report("analysis_report", state.user_goal, state.evidence)
                state.artifacts["report"] = path
                log_step(f"✅ Report created: {path}", "success")

            elif tool == "SLACK":
                log_step("Sending summary and chart to Slack...", "info")
                txt = step.get("args", {}).get("text", "Analysis complete.")
                report_path = state.artifacts.get("report")
                evidence_count = len(state.evidence)
                chart_data = []

                # Try to use last evidence sample for charting
                if state.evidence:
                    last_ev = state.evidence[-1]
                    chart_data = last_ev.get("sample", [])

                summary = f"{txt}\n✅ Completed successfully with {evidence_count} data samples."
                post_to_slack(
                    summary,
                    goal=state.user_goal,
                    report_path=report_path,
                    evidence_count=evidence_count,
                    chart_data=chart_data
                )
                log_step("✅ Slack message sent.", "success")

            else:
                state.risks.append(f"Unknown tool: {tool}")
                log_step(f"⚠️ Unknown tool in plan: {tool}", "warn")

        except Exception as e:
            state.risks.append(f"Step failed ({tool}): {e}")
            log_step(f"❌ Step failed ({tool}): {e}", "error")
    return state


def critic_node(state: AgentState) -> AgentState:
    """Step 3: Review results."""
    if not state.evidence:
        state.risks.append("No SQL evidence produced.")
    for e in state.evidence:
        if e.get("result", {}).get("rows", 0) == 0:
            state.risks.append(f"Empty result for: {e.get('step', {}).get('instruction')}")
    state.done = True
    log_step("🎯 Analysis completed.", "success")
    return state


# --------------------------------------------------
# 🔁 LangGraph Pipeline
# --------------------------------------------------
graph = StateGraph(AgentState)
graph.add_node("plan", plan_node)
graph.add_node("execute", execute_node)
graph.add_node("critic", critic_node)
graph.set_entry_point("plan")
graph.add_edge("plan", "execute")
graph.add_edge("execute", "critic")
graph.add_edge("critic", END)
agent_app = graph.compile()


# --------------------------------------------------
# 🌐 FastAPI Routes
# --------------------------------------------------
@app.get("/")
def home():
    return {"message": "🤖 Autonomous Analyst Agent is running", "endpoints": ["/health", "/run", "/ask-sql"]}


@app.get("/health")
def health_check():
    """Check system health."""
    db_ok = False
    try:
        with engine.begin() as conn:
            conn.exec_driver_sql("SELECT 1;")
        db_ok = True
    except Exception as e:
        print("DB Health Error:", e)

    return {"status": "ok", "db_connected": db_ok, "llm_available": bool(llm), "slack_configured": bool(SLACK_WEBHOOK_URL)}


@app.post("/run")
def run_agent(req: GoalRequest):
    """Execute the full data-to-decision pipeline."""
    try:
        state = AgentState(user_goal=req.goal)
        final = agent_app.invoke(state)

        # Handle dict-based response safely
        done = final.get("done", False)
        artifacts = final.get("artifacts", {})
        risks = final.get("risks", [])
        evidence = final.get("evidence", [])

        return {
            "goal": req.goal,
            "done": done,
            "report": artifacts.get("report"),
            "risks": risks,
            "evidence_count": len(evidence)
        }

    except Exception as e:
        tb = traceback.format_exc(limit=6)
        return JSONResponse(status_code=500, content={"error": str(e), "traceback": tb})


@app.post("/ask-sql")
def ask_sql(query: str = Body(..., embed=True, description="Run a custom SELECT query")):
    """Manual SQL query executor."""
    try:
        result = run_sql(query)
        return {"rows": result["rows"], "columns": result["columns"], "sample": result["sample"]}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    tb = traceback.format_exc(limit=6)
    print("❌ Unhandled exception:\n", tb)
    return JSONResponse(status_code=500, content={"error": str(exc), "traceback": tb})
