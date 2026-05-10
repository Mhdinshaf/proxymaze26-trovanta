# ProxyMaze'26 — Real-Time Proxy Intelligence

A production-grade Python backend for the Torch Labs ProxyMaze'26 Engineering Challenge. Implements continuous proxy pool monitoring, alert lifecycle management, webhook delivery with retries, and Slack/Discord integrations.

## Architecture

```
app/
├── main.py              # FastAPI app + lifespan (background monitor)
├── config.py            # Environment/default settings
├── state.py             # Concurrency-safe in-memory state (asyncio.Lock)
├── models.py            # Pydantic request/response schemas
├── utils.py             # ID generation, timestamps, proxy ID extraction
├── routers/             # API endpoint handlers
│   ├── health.py        # GET /health
│   ├── config.py        # POST/GET /config
│   ├── proxies.py       # POST/GET/DELETE /proxies, GET /proxies/{id}[/history]
│   ├── alerts.py        # GET /alerts
│   ├── webhooks.py      # POST /webhooks
│   ├── integrations.py  # POST /integrations
│   └── metrics.py       # GET /metrics
└── services/            # Business logic
    ├── monitor.py       # Background proxy health-check loop
    ├── alerting.py      # Alert lifecycle state machine
    └── delivery.py      # Webhook/Slack/Discord delivery + retry
```

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Framework | FastAPI (async) |
| HTTP Probes | httpx (async) |
| Validation | Pydantic v2 |
| Background Jobs | asyncio (native event loop) |
| Concurrency | asyncio.Lock |
| Testing | pytest + pytest-asyncio |
| Deployment | Docker + Railway |

## Quick Start

### Prerequisites
- Python 3.12+

### Install & Run

```bash
# Install dependencies
pip install -r requirements.txt

# Start the server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Run Tests

```bash
pytest tests/ -v
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Service health check |
| POST | `/config` | Set monitoring interval & timeout |
| GET | `/config` | Get current config |
| POST | `/proxies` | Load/replace proxy pool |
| GET | `/proxies` | Pool summary + per-proxy state |
| GET | `/proxies/{id}` | Single proxy detail with history |
| GET | `/proxies/{id}/history` | Proxy check history |
| DELETE | `/proxies` | Clear pool (preserves alerts) |
| GET | `/alerts` | All alerts (active + resolved) |
| POST | `/webhooks` | Register webhook receiver |
| POST | `/integrations` | Register Slack/Discord integration |
| GET | `/metrics` | Operational counters |

## Key Design Decisions

### Background Monitoring
- Runs continuously via `asyncio.create_task` in the FastAPI lifespan
- Probes all proxies concurrently using `asyncio.gather`
- `asyncio.Event` allows instant config reload (no stale intervals)

### Alert Lifecycle
- **At most one active alert** at any time
- Continuous breach updates the existing alert in-place (no duplicate fires)
- After resolution, a fresh breach mints a **brand-new alert_id**
- `failed_proxy_ids` always reflects the current set of down proxies

### Webhook Delivery
- Fire-and-forget `asyncio.create_task` per delivery
- Exponential backoff retry on 500/502/503/504
- Exactly-once delivery guaranteed via dedup tracking set

### Concurrency Safety
- All mutable state in a single `AppState` class
- Protected by `asyncio.Lock` — every read/write acquires the lock
- Background monitor acquires lock to update state, releases before webhook delivery

## Railway Deployment

1. Push to GitHub
2. Connect the repo to [Railway](https://railway.app)
3. Railway auto-detects the `Dockerfile` and deploys
4. The `PORT` environment variable is injected automatically

Or deploy manually:

```bash
# Install Railway CLI
npm install -g @railway/cli

# Deploy
railway login
railway init
railway up
```

## License

Built for the Torch Labs ProxyMaze'26 Engineering Challenge.
