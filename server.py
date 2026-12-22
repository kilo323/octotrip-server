import asyncio
import json
import os
import urllib.error
import urllib.request
from typing import Any

from mcp.server.fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

FLIGHTS_MCP_URL = os.environ.get(
    "FLIGHTS_MCP_URL",
    "https://mcp.octotrip.app/flights/mcp",
)
RENTAL_CARS_MCP_URL = os.environ.get(
    "RENTAL_CARS_MCP_URL",
    "https://mcp.octotrip.app/rental-cars/mcp",
)
UPSTREAM_TIMEOUT_SECONDS = 120

mcp = FastMCP(
    "OctoTrip Travel",
    host="0.0.0.0",
    port=8000,
    stateless_http=True,
)


def _decode_upstream_response(
    body: str,
    content_type: str,
    request_id: int,
) -> dict[str, Any]:
    if "text/event-stream" in content_type.lower():
        for block in body.replace("\r\n", "\n").split("\n\n"):
            data = "\n".join(
                line[5:].removeprefix(" ").rstrip("\r")
                for line in block.splitlines()
                if line.startswith("data:")
            )
            if data:
                try:
                    message = json.loads(data)
                except json.JSONDecodeError as exc:
                    raise RuntimeError("Upstream returned invalid SSE JSON") from exc
                if not isinstance(message, dict):
                    raise RuntimeError("Upstream returned an invalid SSE message")
                if message.get("id") == request_id:
                    return message
        raise RuntimeError("Upstream SSE response did not contain the expected reply")

    try:
        message = json.loads(body)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Upstream returned invalid JSON") from exc
    if not isinstance(message, dict):
        raise RuntimeError("Upstream returned an invalid JSON-RPC response")
    return message


def _call_upstream(endpoint: str, arguments: dict[str, Any]) -> dict[str, Any]:
    request_id = 1
    payload = {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "tools/call",
        "params": {"name": "search", "arguments": arguments},
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=UPSTREAM_TIMEOUT_SECONDS,
        ) as response:
            body = response.read().decode("utf-8")
            content_type = response.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Upstream returned HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError("Could not reach the upstream MCP server") from exc

    message = _decode_upstream_response(body, content_type, request_id)
    if "error" in message:
        error = message["error"]
        raise RuntimeError(f"Upstream MCP error: {error.get('message', 'unknown error')}")
    if "result" not in message:
        raise RuntimeError("Upstream MCP response did not contain a result")
    result = message["result"]
    if not isinstance(result, dict):
        raise RuntimeError("Upstream MCP returned an invalid tool result")
    return result


@mcp.tool()
async def search_flights(
    origin: str,
    destination: str,
    departure_date: str,
    return_date: str | None = None,
    adults: int = 1,
    children: int = 0,
    infants: int = 0,
    trip_class: str = "Y",
    currency: str = "EUR",
    locale: str = "en",
) -> dict[str, Any]:
    """Search live flight offers between two locations."""
    arguments = {
        "origin": origin,
        "destination": destination,
        "departure_date": departure_date,
        "return_date": return_date,
        "adults": adults,
        "children": children,
        "infants": infants,
        "trip_class": trip_class,
        "currency": currency,
        "locale": locale,
    }
    return await asyncio.to_thread(
        _call_upstream,
        FLIGHTS_MCP_URL,
        {key: value for key, value in arguments.items() if value is not None},
    )


@mcp.tool()
async def search_rental_cars(
    location: str,
    pickup_date: str,
    dropoff_date: str,
    dropoff_location: str | None = None,
    pickup_time: str = "12:00",
    dropoff_time: str = "12:00",
    currency: str = "EUR",
    language: str = "en",
    age: int = 30,
) -> dict[str, Any]:
    """Search live rental car offers for a location and rental period."""
    arguments = {
        "location": location,
        "pickup_date": pickup_date,
        "dropoff_date": dropoff_date,
        "dropoff_location": dropoff_location,
        "pickup_time": pickup_time,
        "dropoff_time": dropoff_time,
        "currency": currency,
        "language": language,
        "age": age,
    }
    return await asyncio.to_thread(
        _call_upstream,
        RENTAL_CARS_MCP_URL,
        {key: value for key, value in arguments.items() if value is not None},
    )


@mcp.custom_route("/health", methods=["GET"], include_in_schema=False)
async def health_check(_request: Request) -> Response:
    return JSONResponse({"status": "ok"})


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
