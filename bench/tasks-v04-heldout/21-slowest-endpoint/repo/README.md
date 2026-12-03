# shop-api ops data

- `logs/` – raw access logs, one file per UTC day. Line format:
  `<timestamp> <client ip> <method> <path> <status> <latency>ms`
- `dashboards/` – CSV exports from the monitoring dashboard.
- `notes/` – on-call notes.
