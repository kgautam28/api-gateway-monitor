# API Gateway Monitor

An async monitoring tool that health-checks multiple API endpoints, tracks latency/uptime/error rates, detects SLA breaches, and provides a real-time dashboard. Demonstrates understanding of distributed systems observability and API program management.

## Problem Statement

TPMs managing API platforms need real-time visibility into endpoint health, SLA compliance, and performance trends. When SLAs are breached, teams need immediate notification with specific metrics to drive resolution. This tool provides automated monitoring with configurable SLA thresholds and breach detection.

## Features

- **Async Health Checking** — Concurrent endpoint monitoring using asyncio and aiohttp
- **SLA Monitoring** — Configurable uptime, latency (P50/P95/P99), and error rate thresholds
- **Breach Detection** — Automatic SLA breach detection with severity classification
- **Real-time Dashboard** — Live-updating UI with endpoint status cards and breach alerts
- **REST API** — Endpoints for status, SLA metrics, and breach history
- **YAML Configuration** — Declarative endpoint and SLA threshold configuration

## Architecture

```mermaid
graph TD
    A[YAML Config] --> B[Monitor Service]
    B --> C[Async Health Checker]
    C --> D[aiohttp Concurrent Requests]
    D --> E[Health Check Results]
    E --> F[SLA Calculator]
    F --> G[Breach Detector]
    B --> H[FastAPI Server]
    H --> I[Status API]
    H --> J[SLA API]
    H --> K[Breach API]
    H --> L[Dashboard UI]
    L --> M[Auto-Refresh 30s]
```

## Monitoring Flow

```mermaid
sequenceDiagram
    participant M as Monitor Loop
    participant E as Endpoints
    participant S as SLA Calculator
    participant D as Dashboard

    loop Every 30 seconds
        M->>E: Async health check (all endpoints)
        E-->>M: Status + latency
        M->>S: Record results
        S->>S: Calculate uptime, P99, error rate
        S->>S: Check SLA thresholds
        D->>M: Request status
        M-->>D: Metrics + breaches
    end
```

## Tech Stack

| Component | Technology |
|-----------|------------|
| Health Checker | asyncio, aiohttp |
| API Server | FastAPI |
| SLA Engine | NumPy (percentile calculations) |
| Configuration | YAML |
| Dashboard | Vanilla HTML/CSS/JS |

## Setup

```bash
# Clone the repository
git clone https://github.com/kgautam28/api-gateway-monitor.git
cd api-gateway-monitor

# Install dependencies
pip install -r requirements.txt

# Run the monitor
python run.py
# Dashboard at http://localhost:8000
# API docs at http://localhost:8000/docs
```

## Configuration

Edit `config.yaml` to add your own endpoints and SLA thresholds:

```yaml
endpoints:
  - name: "My API"
    url: "https://api.example.com/health"
    method: GET
    sla:
      uptime_pct: 99.9
      latency_p99_ms: 500
      error_rate_pct: 0.1
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/status` | Current health status of all endpoints |
| GET | `/api/sla` | SLA metrics for all endpoints |
| GET | `/api/sla/{name}` | SLA metrics + history for specific endpoint |
| GET | `/api/breaches` | All active SLA breaches |

## Project Structure

```
api-gateway-monitor/
├── run.py                  # Application entry point
├── config.yaml             # Endpoint and SLA configuration
├── requirements.txt
├── monitor/
│   ├── __init__.py
│   ├── checker.py          # Async health check engine
│   └── sla.py              # SLA calculator and breach detector
└── api/
    ├── __init__.py
    └── server.py           # FastAPI server with embedded dashboard
```

## Author

**Gautam Katta** — Technical Program Manager
