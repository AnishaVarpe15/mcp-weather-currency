import requests
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Live Data Server")

HEADERS = {"User-Agent": "ANU-MCP"}


@mcp.tool()
def get_weather(city: str):
    try:
        geo = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": city, "format": "json", "limit": 1},
            headers=HEADERS,
            timeout=20,
        )
        geo.raise_for_status()
        geo = geo.json()

        if not geo:
            return {"error": "City not found"}

        lat = geo[0]["lat"]
        lon = geo[0]["lon"]

        response = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
            },
            timeout=20,
        )
        response.raise_for_status()
        current = response.json()["current"]

        return {
            "city": city.title(),
            "temperature": current["temperature_2m"],
            "humidity": current["relative_humidity_2m"],
            "wind_speed": current["wind_speed_10m"],
        }
    except Exception as e:
        return {"error": f"Unable to fetch weather: {e}"}


@mcp.tool()
def convert_currency(frm: str, to: str, amount: float):
    try:
        data = requests.get(
            "https://open.er-api.com/v6/latest/" + frm.upper(), timeout=20
        ).json()

        if data.get("result") != "success":
            return {"error": "Unable to fetch exchange rate"}

        rate = data["rates"].get(to.upper())
        if rate is None:
            return {"error": f"Unknown currency code: {to}"}

        return {
            "from": frm.upper(),
            "to": to.upper(),
            "amount": amount,
            "rate": rate,
            "converted_amount": round(amount * rate, 2),
        }
    except Exception as e:
        return {"error": f"Unable to convert currency: {e}"}


if __name__ == "__main__":
    mcp.run()