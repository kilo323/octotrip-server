# OctoTrip Travel MCP

A Dockerized MCP gateway that combines OctoTrip flight search and rental car
search behind one Streamable HTTP endpoint. Search requests are forwarded to
the existing OctoTrip MCP servers; this container does not store results or
make bookings.

## Run with Docker Compose

```sh
docker compose up --build -d
```

The MCP endpoint is `http://localhost:8000/mcp`. The container binds only to
localhost by default. Check its health with:

```sh
docker compose ps
```

## Published Docker image

Every push to `main` builds the image (including the Dockerfile's unit tests)
and publishes it to GitHub Container Registry as:

```text
ghcr.io/kilo323/octotrip-server:latest
ghcr.io/kilo323/octotrip-server:<commit-sha>
```

Run the published image with:

```sh
docker run --rm -p 127.0.0.1:8000:8000 ghcr.io/kilo323/octotrip-server:latest
```

If the package is private, authenticate to GitHub Container Registry before
pulling it. To allow anonymous pulls, make the package public in the repository's
**Packages** settings.

The service exposes two tools:

- `search_flights` — forwards flight-search arguments to
  `https://mcp.octotrip.app/flights/mcp`.
- `search_rental_cars` — forwards rental car search arguments to
  `https://mcp.octotrip.app/rental-cars/mcp`.

The Streamable HTTP transport sends event-stream responses when requested by
the MCP client. `/health` is a simple container health-check endpoint.

## Hermes Agent

Register the local MCP endpoint with Hermes:

```sh
hermes mcp add octotrip-travel --url http://localhost:8000/mcp
hermes mcp test octotrip-travel
```

Or add this to `~/.hermes/config.yaml`:

```yaml
mcp_servers:
  octotrip_travel:
    url: "http://localhost:8000/mcp"
```

## Configuration

The default upstreams can be overridden with environment variables:

| Variable | Default |
| --- | --- |
| `FLIGHTS_MCP_URL` | `https://mcp.octotrip.app/flights/mcp` |
| `RENTAL_CARS_MCP_URL` | `https://mcp.octotrip.app/rental-cars/mcp` |

For example, with Docker Compose:

```yaml
services:
  octotrip-mcp:
    environment:
      FLIGHTS_MCP_URL: https://mcp.octotrip.app/flights/mcp
      RENTAL_CARS_MCP_URL: https://mcp.octotrip.app/rental-cars/mcp
```

To build and run without Compose:

```sh
docker build -t octotrip-travel-mcp .
docker run --rm -p 127.0.0.1:8000:8000 octotrip-travel-mcp
```

## Development checks

The Docker image runs the unit tests during its build. To run them locally in a
Python 3.12 environment:

```sh
pip install -r requirements.txt
python -m unittest discover -s tests -v
```
