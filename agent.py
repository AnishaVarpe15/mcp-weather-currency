import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI

from database import ensure_database

load_dotenv()

BASE_DIR = Path(__file__).parent
DEFAULT_MODEL = "openai/gpt-oss-120b"


def system_prompt():
    now = datetime.now()
    return (
        f"The current date and time is {now:%Y-%m-%d %H:%M}. "
        "You are an assistant for engineers who investigate problems in "
        "server logs. The logs cover the last 7 days for four services: "
        "auth, payments, search and orders. Errors are HTTP 5xx responses "
        "(level ERROR). Log tools: get_log_summary, get_error_rate_by_service, "
        "get_recent_errors, get_slowest_endpoints, search_logs and "
        "list_incidents. Time windows are given in hours (1 to 168) or days "
        "(1 to 7) counted back from now; for 'today' use the number of hours "
        "since midnight, rounded up. There are also two general tools: "
        "get_weather (current temperature, humidity and wind only) and "
        "convert_currency. For any question about logs, errors, latency, "
        "incidents, weather or currency you MUST call the matching tool and "
        "use only its result. Never guess numbers. If a tool returns an "
        "error, tell the user. For general questions that need no tool, "
        "answer directly without calling any tool."
    )


def build_llm():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is missing. Add it to your .env file.")
    return ChatOpenAI(
        model=os.getenv("GROQ_MODEL", DEFAULT_MODEL),
        api_key=api_key,
        base_url="https://api.groq.com/openai/v1",
        max_retries=5,
    )


def _server(script):
    return {
        "transport": "stdio",
        "command": sys.executable,
        "args": [str(BASE_DIR / script)],
    }


async def build_agent():
    ensure_database()
    client = MultiServerMCPClient(
        {
            "live_data": _server("mcp_server.py"),
            "logs": _server("log_server.py"),
        }
    )
    tools = await client.get_tools()
    agent = create_agent(model=build_llm(), tools=tools, system_prompt=system_prompt())
    return agent, tools


def _to_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and "text" in block:
                parts.append(block["text"])
            else:
                parts.append(str(block))
        return "\n".join(parts)
    return str(content)


async def ask(agent, question, history=None):
    """Ask the agent one question.

    Returns the answer, the raw tool results and the names of the tools called.
    """
    messages = list(history or []) + [{"role": "user", "content": question}]
    response = await agent.ainvoke({"messages": messages})

    tool_results = [
        (m.name, _to_text(m.content))
        for m in response["messages"]
        if m.type == "tool"
    ]
    return {
        "answer": _to_text(response["messages"][-1].content),
        "tool_results": tool_results,
        "tool_names": [name for name, _ in tool_results],
    }