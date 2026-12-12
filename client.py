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


async def main():
    llm = ChatOpenAI(
        model="llama-3.3-70b-versatile",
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

    agent = create_agent(model=llm, tools=tools)

    response = await agent.ainvoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": (
                        "I'm travelling from India to Dubai tomorrow. "
                        "Check the current weather in Dubai and tell me what "
                        "clothes I should pack. Also convert 500 USD to AED "
                        "using the current exchange rate and tell me "
                        "approximately how much money I'll receive."
                    ),
                }
            ]
        }
    )

    print(response["messages"][-1].content)


if __name__ == "__main__":
    asyncio.run(main())