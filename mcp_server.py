import requests
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Live Data Server")

HEADERS = {"User-Agent": "5MinutesEngineering-MCP"}


@mcp.tool()
def get_weather(city: str):
    geo = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": city, "format": "json", "limit": 1},
        headers=HEADERS,
    ).json()

    if not geo:
        return {"error": "City not found"}

    lat = geo[0]["lat"]
    lon = geo[0]["lon"]

    current = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
        },
    ).json()["current"]

    return {
        "city": city.title(),
        "temperature": current["temperature_2m"],
        "humidity": current["relative_humidity_2m"],
        "wind_speed": current["wind_speed_10m"],
    }


@mcp.tool()
def convert_currency(frm: str, to: str, amount: float):
    data = requests.get(
        "https://open.er-api.com/v6/latest/" + frm.upper(), timeout=20
    ).json()

    if data["result"] != "success":
        return {"error": "Unable to fetch exchange rate"}

    rate = data["rates"][to.upper()]

    return {
        "from": frm.upper(),
        "to": to.upper(),
        "amount": amount,
        "rate": rate,
        "converted_amount": round(amount * rate, 2),
    }


if __name__ == "__main__":
    mcp.run()
    