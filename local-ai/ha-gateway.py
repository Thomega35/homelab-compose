import json
import os
import urllib.error
import urllib.parse
import urllib.request

from mcp.server.mcpserver import MCPServer


HA_BASE_URL = os.environ["HA_BASE_URL"]
TOKEN_PATH = os.environ["HA_TOKEN_FILE"]

mcp = MCPServer("Hermes Home Assistant read-only gateway")


def _token() -> str:
    with open(TOKEN_PATH, encoding="utf-8") as token_file:
        token = token_file.read().strip()
    if not token:
        raise RuntimeError("Home Assistant token is empty")
    return token


def _get(path: str):
    request = urllib.request.Request(
        urllib.parse.urljoin(f"{HA_BASE_URL}/", path.lstrip("/")),
        headers={
            "Authorization": f"Bearer {_token()}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise ValueError("Home Assistant resource not found") from error
        raise RuntimeError(f"Home Assistant returned HTTP {error.code}") from error


@mcp.tool()
def list_entities(domain: str = "", limit: int = 100) -> list[dict]:
    """List Home Assistant entities, optionally filtered by domain and capped at 100."""
    limit = max(1, min(limit, 100))
    states = _get("/api/states")
    if domain:
        states = [item for item in states if item["entity_id"].startswith(f"{domain}.")]
    return [
        {
            "entity_id": item["entity_id"],
            "state": item["state"],
            "friendly_name": item.get("attributes", {}).get("friendly_name"),
            "supported_features": item.get("attributes", {}).get("supported_features"),
        }
        for item in states[:limit]
    ]


@mcp.tool()
def get_state(entity_id: str) -> dict:
    """Read one Home Assistant entity state by exact entity_id."""
    if not entity_id or not entity_id.startswith(tuple(f"{domain}." for domain in (
        "binary_sensor", "button", "calendar", "climate", "cover", "device_tracker",
        "event", "fan", "humidifier", "input_boolean", "input_button", "input_datetime",
        "input_number", "input_select", "input_text", "light", "lock", "media_player",
        "number", "person", "scene", "schedule", "select", "sensor", "siren", "switch",
        "text", "todo", "update", "vacuum", "valve", "water_heater", "weather", "zone",
    ))):
        raise ValueError("Invalid Home Assistant entity_id")
    return _get(f"/api/states/{urllib.parse.quote(entity_id, safe='')}")


@mcp.tool()
def get_services() -> list[dict]:
    """List Home Assistant service domains. This gateway cannot call any service."""
    services = _get("/api/services")
    return [
        {
            "domain": item["domain"],
            "services": sorted(item.get("services", {}).keys()),
        }
        for item in services
    ]


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8082)
