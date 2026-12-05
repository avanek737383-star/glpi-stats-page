# glpi-stats-page

Private backup of the home-network desk clock & GLPI dashboard service
that runs on the home server (NUC, `/home/avanek/home-net-clock`,
port 8104). It serves the always-on iPad Air (iOS 12.5.8) desk clock page
and a GLPI-only fleet dashboard: GLPI-inventoried computers with live
device status, fed by the GLPI database and LAN ARP data.

## Files

- `server.py` — the Python service (clock/dashboard page, GLPI DB
  enrichment, ARP reachability)
- `index.html` — the legacy-Safari (ES5) appliance page for the iPad
- `reporter.py` / `reporter.ps1` — per-host telemetry reporters that
  feed the service

## NOT in this repo (by design)

- The GLPI database password — `server.py` reads it at runtime from the
  GLPI installation's own `.env` file on the server; no credential is
  stored in this code.
- `server.log`, `server-error.log`, `*.bak-*` backups — runtime and
  backup files; they live only on the server.

## Audit note

All files were scanned for embedded credentials before pushing
(Dec 5, 2026): no literal passwords, API keys, or tokens found — the one
credential the service needs is read from a server-side `.env` at
runtime, and that file is not part of this repo. Production code on the
server remains the source of truth; this repo is a safety copy, not a
deploy source.
