import asyncio
import os

import streamlit as st

from agent import ask, build_agent

st.set_page_config(page_title="MCP Log Monitor", page_icon="🛰️")

# On Streamlit Community Cloud, secrets come from st.secrets instead of .env.
for key in ("GROQ_API_KEY", "GROQ_MODEL"):
    if key not in os.environ:
        try:
            os.environ[key] = st.secrets[key]
        except Exception:
            pass

st.title("🛰️ MCP Log Monitor")
st.caption(
    "Ask questions about server errors, latency and incidents in plain "
    "English. An AI agent answers by calling MCP tools over a log database "
    "(synthetic demo data)."
)

with st.sidebar:
    st.header("Try asking")
    st.markdown(
        "- Give me an overview of the server logs\n"
        "- Which service has the highest error rate in the last 24 hours?\n"
        "- Were there any incidents this week?\n"
        "- What are the slowest endpoints?\n"
        "- Show the latest errors in the payments service\n"
        "- Find 404 responses from the search service\n"
        "- Show login requests slower than 1000 ms"
    )
    st.info("All log data is randomly generated for demonstration.")

if "messages" not in st.session_state:
    st.session_state.messages = []


def show(text):
    # Escape $ so Streamlit does not treat amounts like $500 as math.
    st.markdown(text.replace("$", "\\$"))


def show_tools(tools):
    for name, content in tools:
        with st.expander(f"Live data from {name}"):
            st.code(content)


async def run(question, history):
    agent, _ = await build_agent()
    return await ask(agent, question, history)


for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        show(message["content"])
        show_tools(message.get("tools", []))

question = st.chat_input("Ask about errors, latency or incidents...")

if question:
    history = [
        {"role": m["role"], "content": m["content"]}
        for m in st.session_state.messages
    ]
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        show(question)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                result = asyncio.run(run(question, history))
                answer, tools = result["answer"], result["tool_results"]
            except Exception as e:
                answer, tools = f"Sorry, something went wrong: {e}", []
        show(answer)
        show_tools(tools)

    st.session_state.messages.append(
        {"role": "assistant", "content": answer, "tools": tools}
    )
    