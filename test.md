# Test Guide

## Run the test suite

```bash
pytest tests/ -v
```

## What is covered

The test suite validates API contract behavior and alert lifecycle rules:

- **Health**: `/health` returns `{"status":"ok"}`.
- **Config**: `/config` accepts updates, returns current config, ignores unknown fields.
- **Proxies**: `/proxies` load/replace behavior, `/proxies/{id}` and `/history`, and delete semantics.
- **Alerts**: `/alerts` returns active + resolved alerts with required fields.
- **Webhooks**: `/webhooks` registration and unknown fields.
- **Integrations**: `/integrations` registration for Slack/Discord and unknown fields.
- **Metrics**: `/metrics` counters reflect pool and alert state.
- **Alert lifecycle**: fire → resolve → re-breach, no duplicate active alerts, and failed-proxy accuracy.

## Notes

- Tests use an in-process FastAPI client and **disable the background monitor** to keep behavior deterministic.
- State is reset between tests.
