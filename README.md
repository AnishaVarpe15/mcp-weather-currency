# MCP Weather & Currency Agent

An MCP (Model Context Protocol) server that exposes two live-data tools, a weather lookup and a currency converter, plus a LangChain agent that connects to the server and decides when to call them. The LLM is `openai/gpt-oss-120b` running on Groq's free tier.

## How it works

1. `client.py` starts `mcp_server.py` as a subprocess over stdio.
2. The client loads the server's tools through `langchain-mcp-adapters`.
3. A LangChain agent receives the user's question and calls the tools it needs.
4. The agent combines the live results into a final answer.

## Tools

| Tool | Description | Data source |
|---|---|---|
| `get_weather(city)` | Current temperature, humidity and wind speed | Nominatim (geocoding) + Open-Meteo |
| `convert_currency(frm, to, amount)` | Converts an amount using the live exchange rate | open.er-api.com |

## Project structure

```
mcp-weather-currency/
├── mcp_server.py       # MCP server with get_weather and convert_currency
├── client.py           # LangChain agent that connects to the server
├── requirements.txt    # Python dependencies
├── .env.example        # Template for the required environment variable
├── .gitignore
└── README.md
```

## Setup

1. Clone the repo and open the folder.
2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   venv\Scripts\activate        # Windows
   source venv/bin/activate     # Mac/Linux
   ```
3. Install the dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Get a free API key from https://console.groq.com
5. Copy `.env.example` to `.env` and add your key:
   ```
   GROQ_API_KEY=your_key_here
   ```
6. Run the agent:
   ```bash
   python client.py
   ```

## Example output

Query sent to the agent:

> I'm travelling from India to Dubai tomorrow. Check the current weather in Dubai and tell me what clothes I should pack. Also convert 500 USD to AED using the current exchange rate and tell me approximately how much money I'll receive.

Output:

```
Available Tools : 2
- get_weather
- convert_currency

...

| **Comfortable walking shoes** | For exploring markets, malls, and the city. |
| **Scarf or shawl** | Handy for extra warmth on planes, in hotels, or for modest dress if you visit religious sites. |
| **Sunscreen (SPF 30 +)** | Essential even in winter to avoid sunburn. |
| **Light rain jacket (optional)** | Very occasional showers - a packable rain shell won't hurt. |

**Currency conversion**

Using the latest exchange-rate data I retrieved:

- **500 USD x 3.6725 AED/USD = 1,836.25 AED**

So you'll receive **about 1,836 AED** for 500 USD (rounded to the nearest dirham).
```

The weather and exchange-rate values come from live APIs, so your numbers and the model's wording will differ from run to run.

## Tech stack

- Python
- MCP (`mcp`, FastMCP)
- LangChain and `langchain-mcp-adapters`
- Groq API (OpenAI-compatible endpoint) via `langchain-openai`

