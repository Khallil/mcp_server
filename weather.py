from typing import Any # Utile pour spécifier un format de return de fonction imprévisible
# Librairie pour faire des requêtes HTTP / Async enable contrairement à "requests" qui est Sync only
import httpx 
# Import de la librairie encapsulant déjà la classe serveur MCP
from mcp.server.fastmcp import FastMCP 

# Initialize FastMCP server
mcp = FastMCP("weather")

# Constants
NWS_API_BASE = "https://api.weather.gov" # URL target des requêtes HTTP
USER_AGENT = "weather-app/1.0" # User Agent pour pouvoir faire des query HTTP, standard de transparence, evite les blocages côté serveur

# Standard - Fonction de call d'une URL de api.weather.gov
async def make_nws_request(url: str) -> dict[str, Any] | None:
    """Make a request to the NWS API with proper error handling."""
    headers = {"User-Agent": USER_AGENT, "Accept": "application/geo+json"}
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers, timeout=30.0)
            response.raise_for_status()
            return response.json()
        except Exception:
            return None

# Standard - Fonction de récupération d'info d'un dict lorsqu'une alerte est reçu
def format_alert(feature: dict) -> str:
    """Format an alert feature into a readable string."""
    props = feature["properties"]
    return f"""
                Event: {props.get("event", "Unknown")}
                Area: {props.get("areaDesc", "Unknown")}
                Severity: {props.get("severity", "Unknown")}
                Description: {props.get("description", "No description available")}
                Instructions: {props.get("instruction", "No specific instructions provided")}
            """

# MCP Tool - Allow agent to call the api.weather.gov when user ask to get alerts for a US state
@mcp.tool() # JSON-RPC 2.0 based exchange protocol
async def get_alerts(state: str) -> str:
    """Get weather alerts for a US state.

    Args:
        state: Two-letter US state code (e.g. CA, NY)
    """
    # Call https://api.weather.gov/alerts/active/area/[state(CA, NY,...)]
    url = f"{NWS_API_BASE}/alerts/active/area/{state}"
    data = await make_nws_request(url)

    # Error handlers
    if not data or "features" not in data:
        return "Unable to fetch alerts or no alerts found."

    if not data["features"]:
        return "No active alerts for this state."
    # -------------------- #

    # Parse the dict info and return in with line breaks for better readability
    alerts = [format_alert(feature) for feature in data["features"]]
    return "\n---\n".join(alerts)

# MCP Tool - Allow agent to get the next 5 forecast of weather given a latitude/longitude
@mcp.tool() # JSON-RPC 2.0 based exchange protocol
async def get_forecast(latitude: float, longitude: float) -> str:
    """Get weather forecast for a location.

    Args:
        latitude: Latitude of the location
        longitude: Longitude of the location
    """

    # First get the forecast grid endpoint
    points_url = f"{NWS_API_BASE}/points/{latitude},{longitude}"
    points_data = await make_nws_request(points_url)

    # Error handlers
    if not points_data:
        return "Unable to fetch forecast data for this location."
    # ------------- #

    # Get the forecast URL from the points response
    forecast_url = points_data["properties"]["forecast"]
    forecast_data = await make_nws_request(forecast_url)

     # Format the periods into a readable forecast
    periods = forecast_data["properties"]["periods"]
    forecasts = []
    for period in periods[:5]:  # Only show next 5 periods
        forecasts.append(
                    f"""
                    {period["name"]}:
                    Temperature: {period["temperature"]}°{period["temperatureUnit"]}
                    Wind: {period["windSpeed"]} {period["windDirection"]}
                    Forecast: {period["detailedForecast"]}
                    """
        )
    return "\n---\n".join(forecasts)

def main():
    # Initialize and run the server
    mcp.run(transport="stdio") # can be HTTP, but for local, we use stdio (terminal based)

if __name__ == "__main__":
    main()