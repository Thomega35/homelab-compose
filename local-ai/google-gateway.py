import base64
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, time as dt_time, timedelta, timezone
from zoneinfo import ZoneInfo

from mcp.server.mcpserver import MCPServer


TOKEN_PATH = os.environ["GOOGLE_TOKEN_FILE"]
CLIENT_SECRET_PATH = os.environ["GOOGLE_CLIENT_SECRET_FILE"]
MAX_RESULTS = 20
LOCAL_TIMEZONE = ZoneInfo("Europe/Paris")

mcp = MCPServer("Hermes Google read-only gateway")


def _load_json(path: str) -> dict:
    with open(path, encoding="utf-8") as source:
        return json.load(source)


def _credentials() -> dict:
    token = _load_json(TOKEN_PATH)
    client = _load_json(CLIENT_SECRET_PATH)["installed"]
    expiry = token.get("expiry")
    expired = not token.get("token")
    if expiry:
        try:
            from datetime import datetime

            expired = datetime.fromisoformat(expiry.replace("Z", "+00:00")).timestamp() <= time.time() + 60
        except ValueError:
            expired = True
    if expired:
        data = urllib.parse.urlencode(
            {
                "client_id": client["client_id"],
                "client_secret": client["client_secret"],
                "refresh_token": token["refresh_token"],
                "grant_type": "refresh_token",
            }
        ).encode()
        request = urllib.request.Request(client["token_uri"], data=data, method="POST")
        with urllib.request.urlopen(request, timeout=20) as response:
            refreshed = json.load(response)
        token["token"] = refreshed["access_token"]
    return token


def _get(url: str, params: dict | None = None):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {_credentials()['token']}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


@mcp.tool()
def gmail_search(query: str, max_results: int = 10) -> list[dict]:
    """Search Gmail in read-only mode and return metadata plus short snippets."""
    max_results = max(1, min(max_results, MAX_RESULTS))
    listing = _get(
        "https://gmail.googleapis.com/gmail/v1/users/me/messages",
        {"q": query, "maxResults": max_results},
    )
    results = []
    for item in listing.get("messages", []):
        message = _get(
            f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{item['id']}",
            {"format": "metadata", "metadataHeaders": "From,To,Subject,Date"},
        )
        headers = {
            header["name"].lower(): header["value"]
            for header in message.get("payload", {}).get("headers", [])
        }
        results.append(
            {
                "message_id": message["id"],
                "thread_id": message.get("threadId"),
                "from": headers.get("from"),
                "to": headers.get("to"),
                "subject": headers.get("subject"),
                "date": headers.get("date"),
                "snippet": message.get("snippet"),
                "labels": message.get("labelIds", []),
            }
        )
    return results


def _decode_body(message: dict) -> str:
    def parts(payload):
        data = payload.get("body", {}).get("data")
        if data:
            return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode(
                "utf-8", errors="replace"
            )
        return "\n".join(parts(part) for part in payload.get("parts", []))

    return parts(message.get("payload", {}))


@mcp.tool()
def gmail_get(message_id: str) -> dict:
    """Read one Gmail message body and metadata. This gateway cannot send or modify mail."""
    if not message_id or len(message_id) > 128:
        raise ValueError("Invalid Gmail message id")
    message = _get(
        f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{urllib.parse.quote(message_id, safe='')}",
        {"format": "full"},
    )
    headers = {
        header["name"].lower(): header["value"]
        for header in message.get("payload", {}).get("headers", [])
    }
    return {
        "message_id": message["id"],
        "thread_id": message.get("threadId"),
        "from": headers.get("from"),
        "to": headers.get("to"),
        "subject": headers.get("subject"),
        "date": headers.get("date"),
        "body": _decode_body(message),
    }


@mcp.tool()
def calendar_list(time_min: str = "", time_max: str = "", max_results: int = 20) -> list[dict]:
    """List events. Dates accept RFC3339, YYYY-MM-DD, today, tomorrow, today+N, or tomorrow+N."""
    max_results = max(1, min(max_results, MAX_RESULTS))
    requested_min = _calendar_time(time_min) if time_min else ""
    requested_max = _calendar_time(time_max) if time_max else ""
    if requested_min and not requested_max and _is_date_only_input(time_min):
        requested_max = _next_day(requested_min)
    params = {
        "singleEvents": "true",
        "orderBy": "startTime",
        "maxResults": max_results,
    }
    if requested_min:
        params["timeMin"] = requested_min
    if requested_max:
        params["timeMax"] = requested_max
    result = _get(
        "https://www.googleapis.com/calendar/v3/calendars/primary/events",
        params,
    )
    return [
        {
            "event_id": item["id"],
            "summary": item.get("summary"),
            "start": item.get("start", {}).get("dateTime")
            or item.get("start", {}).get("date"),
            "end": item.get("end", {}).get("dateTime")
            or item.get("end", {}).get("date"),
            "location": item.get("location"),
            "description": item.get("description"),
            "status": item.get("status"),
        }
        for item in result.get("items", [])
    ]


def _is_date_only_input(value: str) -> bool:
    value = value.strip().lower()
    return value.startswith(("today", "tomorrow")) or (
        len(value) == 10 and value[4] == "-" and value[7] == "-"
    )


def _calendar_time(value: str) -> str:
    value = value.strip()
    normalized = value.lower()
    for prefix in ("today", "tomorrow"):
        if normalized == prefix or normalized.startswith(prefix + "+"):
            offset = 0
            if "+" in normalized:
                offset = int(normalized.split("+", 1)[1])
            day = datetime.now(LOCAL_TIMEZONE).date()
            if prefix == "tomorrow":
                offset += 1
            day += timedelta(days=offset)
            return datetime.combine(day, dt_time.min, LOCAL_TIMEZONE).isoformat()
    if len(value) == 10 and value[4] == "-" and value[7] == "-":
        day = date.fromisoformat(value)
        return datetime.combine(day, dt_time.min, LOCAL_TIMEZONE).isoformat()
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=LOCAL_TIMEZONE)
    return parsed.isoformat()


def _next_day(value: str) -> str:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return (parsed + timedelta(days=1)).isoformat()


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8083)
