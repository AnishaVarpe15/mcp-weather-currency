import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

load_dotenv()

SERVER_PATH = str(Path(__file__).parent / "mcp_server.py")

SYSTEM_PROMPT = (
    "You are a travel assistant. You have two tools: get_weather and "
    "convert_currency. For ANY question involving current weather, temperature, "
    "humidity or wind, you MUST call get_weather and use only its result. "
    "For ANY currency conversion, you MUST call convert_currency and use only "
    "its result. Never guess or answer these from memory. If a tool returns an "
    "error, tell the user instead of making up numbers. Weather data only "
    "contains temperature, humidity and wind speed, so do not claim to know "
    "about rain. For other travel advice, use general knowledge and say it may "
    "not be up to date."
)


async def main():
    llm = ChatOpenAI(
        model="openai/gpt-oss-120b",
        api_key=os.getenv("GROQ_API_KEY"),
        base_url="https://api.groq.com/openai/v1",
    )

    client = MultiServerMCPClient(
        {
            "live_data": {
                "transport": "stdio",
                "command": sys.executable,
                "args": [SERVER_PATH],
            }
        }
    )

    tools = await client.get_tools()
    print(f"Available Tools : {len(tools)}")
    for tool in tools:
        print("-", tool.name)

    agent = create_agent(model=llm, tools=tools, system_prompt=SYSTEM_PROMPT)

    print("\nAsk your question (type 'exit' to quit).")
    while True:
        question = (await asyncio.to_thread(input, "\nYou: ")).strip()

        if question.lower() in ("exit", "quit"):
            break
        if not question:
            continue

        response = await agent.ainvoke(
            {"messages": [{"role": "user", "content": question}]}
        )

        print()
        for message in response["messages"]:
            if message.type == "tool":
                print(f"[live data from tool '{message.name}'] {message.content}")

        print("\nAgent:", response["messages"][-1].content)


if __name__ == "__main__":
    asyncio.run(main())