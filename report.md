# API Report — ProxyMaze'26

All endpoints accept and return JSON unless stated otherwise. Unknown fields in JSON request bodies are accepted and ignored.

## Endpoint index

| Method | Path | Description | Success |
|---|---|---|---|
| GET | `/health` | Service health check | 200 |
| POST | `/config` | Set monitoring interval & timeout | 200 |
| GET | `/config` | Get current config | 200 |
| POST | `/proxies` | Load or replace proxy pool | 201 |
| GET | `/proxies` | Pool summary and per-proxy state | 200 |
| GET | `/proxies/{id}` | Single proxy detail with history | 200 / 404 |
| GET | `/proxies/{id}/history` | Proxy check history | 200 / 404 |
| DELETE | `/proxies` | Clear pool (alerts preserved) | 204 |
| GET | `/alerts` | All alerts (active + resolved) | 200 |
| POST | `/webhooks` | Register webhook receiver | 201 |
| POST | `/integrations` | Register Slack/Discord integration | 201 |
| GET | `/metrics` | Operational counters | 200 |

## Conventions

- **Proxy ID**: last path segment of the URL (e.g., `.../proxy/px-101` → `px-101`).
- **Alert threshold**: `0.20`.
- **Timestamp format**: ISO 8601 UTC, e.g., `2026-04-24T10:15:30Z`.

---

## GET `/health`

**Response 200**
```json
{ "status": "ok" }
```

---

## POST `/config`

**Request**
```json
{ "check_interval_seconds": 15, "request_timeout_ms": 3000 }
```

**Response 200**
```json
{ "check_interval_seconds": 15, "request_timeout_ms": 3000 }
```

---

## GET `/config`

**Response 200**
```json
{ "check_interval_seconds": 15, "request_timeout_ms": 3000 }
```

---

## POST `/proxies`

**Request**
```json
{
  "proxies": [
    "https://proxy-provider.example/proxy/px-101",
    "https://proxy-provider.example/proxy/px-102"
  ],
  "replace": true
}
```

**Response 201**
```json
{
  "accepted": 2,
  "proxies": [
    { "id": "px-101", "url": "https://proxy-provider.example/proxy/px-101", "status": "pending" },
    { "id": "px-102", "url": "https://proxy-provider.example/proxy/px-102", "status": "pending" }
  ]
}
```

Notes:
- `replace: true` clears the pool first; `false` (or omitted) appends.
- Newly accepted proxies start as `pending` until the first real probe completes.

---

## GET `/proxies`

**Response 200**
```json
{
  "total": 10,
  "up": 7,
  "down": 3,
  "failure_rate": 0.3,
  "proxies": [
    {
      "id": "px-101",
      "url": "https://proxy-provider.example/proxy/px-101",
      "status": "up",
      "last_checked_at": "2026-04-24T10:15:30Z",
      "consecutive_failures": 0
    }
  ]
}
```

---

## GET `/proxies/{id}`

**Response 200**
```json
{
  "id": "px-101",
  "url": "https://proxy-provider.example/proxy/px-101",
  "status": "up",
  "last_checked_at": "2026-04-24T10:15:30Z",
  "consecutive_failures": 0,
  "total_checks": 12,
  "uptime_percentage": 91.7,
  "history": [
    { "checked_at": "2026-04-24T10:15:30Z", "status": "up" }
  ]
}
```

**Response 404**
```json
{ "detail": "Proxy not found" }
```

---

## GET `/proxies/{id}/history`

**Response 200**
```json
[
  { "checked_at": "2026-04-24T10:15:30Z", "status": "up" },
  { "checked_at": "2026-04-24T10:16:00Z", "status": "down" }
]
```

**Response 404**
```json
{ "detail": "Proxy not found" }
```

---

## DELETE `/proxies`

**Response 204**

No body. Clears the proxy pool but preserves alert history.

---

## GET `/alerts`

**Response 200**
```json
[
  {
    "alert_id": "alert-a1b2c3",
    "status": "active",
    "failure_rate": 0.3,
    "total_proxies": 10,
    "failed_proxies": 3,
    "failed_proxy_ids": ["px-103", "px-104", "px-105"],
    "threshold": 0.2,
    "fired_at": "2026-04-24T10:20:00Z",
    "resolved_at": null,
    "message": "Proxy pool failure rate exceeded threshold"
  }
]
```

---

## POST `/webhooks`

**Request**
```json
{ "url": "https://receiver.example/proxywatch-webhook" }
```

**Response 201**
```json
{ "webhook_id": "wh-123", "url": "https://receiver.example/proxywatch-webhook" }
```

---

## POST `/integrations`

**Slack request**
```json
{
  "type": "slack",
  "webhook_url": "https://receiver.example/slack",
  "username": "ProxyWatch",
  "events": ["alert.fired", "alert.resolved"]
}
```

**Discord request**
```json
{
  "type": "discord",
  "webhook_url": "https://receiver.example/discord",
  "username": "ProxyWatch",
  "events": ["alert.fired", "alert.resolved"]
}
```

**Response 201**
```json
{ "integration_id": "int-123", "type": "slack", "webhook_url": "https://receiver.example/slack" }
```

---

## GET `/metrics`

**Response 200**
```json
{
  "total_checks": 120,
  "current_pool_size": 10,
  "active_alerts": 1,
  "total_alerts": 3,
  "webhook_deliveries": 4
}
```

---

## Webhook event payloads

**alert.fired**
```json
{
  "event": "alert.fired",
  "alert_id": "alert-a1b2c3",
  "fired_at": "2026-04-24T10:20:00Z",
  "failure_rate": 0.3,
  "total_proxies": 10,
  "failed_proxies": 3,
  "failed_proxy_ids": ["px-103", "px-104", "px-105"],
  "threshold": 0.2,
  "message": "Proxy pool failure rate exceeded threshold"
}
```

**alert.resolved**
```json
{
  "event": "alert.resolved",
  "alert_id": "alert-a1b2c3",
  "resolved_at": "2026-04-24T10:30:00Z"
}
```

---

## Slack integration payload (bonus)

**alert.fired** / **alert.resolved** payloads are delivered in Slack format:
```json
{
  "username": "ProxyWatch",
  "text": "🚨 Alert Fired: Proxy pool failure rate exceeded threshold",
  "attachments": [
    {
      "color": "#FF0000",
      "fields": [
        { "title": "Alert ID", "value": "alert-a1b2c3" },
        { "title": "Failure Rate", "value": "0.3" },
        { "title": "Failed Proxies", "value": "3" },
        { "title": "Threshold", "value": "0.2" },
        { "title": "Failed IDs", "value": "px-103, px-104, px-105" },
        { "title": "Fired At", "value": "2026-04-24T10:20:00Z" }
      ],
      "footer": "ProxyMaze Alert System",
      "ts": 1713954000
    }
  ]
}
```

---

## Discord integration payload (bonus)

**alert.fired** / **alert.resolved** payloads are delivered in Discord format:
```json
{
  "embeds": [
    {
      "title": "🚨 Alert Fired",
      "description": "Proxy pool failure rate exceeded threshold",
      "color": 16711680,
      "fields": [
        { "name": "Alert ID", "value": "alert-a1b2c3", "inline": true },
        { "name": "Failure Rate", "value": "0.3", "inline": true },
        { "name": "Failed Proxies", "value": "3", "inline": true },
        { "name": "Threshold", "value": "0.2", "inline": true },
        { "name": "Failed IDs", "value": "px-103, px-104, px-105", "inline": false }
      ],
      "footer": { "text": "ProxyMaze Alert System" }
    }
  ]
}
```
