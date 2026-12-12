# MCP Weather & Currency Agent

An MCP server exposing live weather and currency-conversion tools, used by a
LangChain agent (GPT-4o-mini) via langchain-mcp-adapters.

## Setup
1. `python -m venv venv` and activate it
2. `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and add your OpenAI API key
4. `python client.py`

## Project structure
- `mcp_server.py`: MCP server with `get_weather` and `convert_currency` tools
- `client.py`: LangChain agent that connects to the server and answers a query
- `requirements.txt`: Python dependencies
- `.env.example`: template for the required environment variable

