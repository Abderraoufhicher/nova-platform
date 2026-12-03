# nova-platform

## Agent service authentication and API keys

The dedicated agent identity is `agents-service@nova.local`. It is not the owner account.
Set `AGENTS_SERVICE_PASSWORD` (at least 16 characters) and
`AGENTS_SERVICE_COMPANY_IDS` (comma-separated active company UUIDs) in the
runtime environment, then run:

```bash
python -m scripts.seed_agent_service
```

The seed script grants only `procurement_user` membership on the explicitly
listed companies, with award approval disabled. It does not grant admin access.

Exchange the service account credentials as form data at
`POST /auth/service-token` (`username=agents-service@nova.local`,
`password=...`). This returns a 90-day JWT. While authenticated, create a
revocable API key with `POST /tokens` and JSON body
`{"name":"NOVA agents","expires_in_days":90}`. The raw API key is shown once;
only its SHA-256 hash is stored. Use it as `X-API-Key`. List keys with
`GET /tokens` and revoke one with `DELETE /tokens/{id}`.

`POST /auth/login` remains the existing form-encoded OAuth2 login flow and
continues issuing the normal short-lived access token.

## Agent events, pagination, CORS and rate limits

- `GET /agents/events` supports `company_id`, `since`, `event_type`, and
  `status`; results are newest first and remain company-scoped.
- JSON list responses under `/procurement/*` and `/agents/events` accept
  `limit` (default 50, maximum 200) and `offset` (default 0), and return
  `X-Total-Count` plus a `Link` header.
- API requests are limited to 60 per minute per API key or caller identity.
  The in-process limiter is per application worker; set `RATE_LIMIT_REDIS_URL`
  when shared multi-instance enforcement is required.
- Set `CORS_ORIGINS` to a comma-separated origin allowlist. A wildcard is
  suitable only for temporary development; do not combine wildcard origins
  with credentialed browser requests.
- `GET /health` is public for Render health checks.

Outlook/Microsoft Graph and WhatsApp Business Cloud API readiness variables
are already defined in settings and the procurement integration-readiness
endpoint. This change keeps those integrations unconfigured until credentials
and provider setup are supplied.
