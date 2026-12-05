# NOVA Self-Hosted — Initial Single-Node Deployment

This is an initial self-hosting package for a customer-controlled server. It is not a high-availability design or a certification that every NOVA feature is independent of external services.

## What runs on the customer's server

- PostgreSQL 16 stores the NOVA application database.
- The NOVA API runs as a non-root user in its own container.
- The frontend runs in an unprivileged Nginx container and proxies API paths over the private Compose network.
- PostgreSQL and the API are not published directly to the host. The web container binds to `127.0.0.1:8080`.
- PostgreSQL data is stored in the named Docker volume `nova_postgres_data`.

No external database, Redis, object store or paid hosting provider is required for this initial stack. Optional integrations such as ASI:One, SMTP, Dynamics 365 and WhatsApp remain separately configured and may have their own costs.

## Prerequisites

- A maintained Linux server with Docker Engine and the Docker Compose plugin.
- A domain name and a TLS reverse proxy already managed by the company (or a company-managed VPN for private access).
- Firewall rules that expose only the approved HTTPS entry point. Do not expose PostgreSQL port 5432 or API port 8000 to the public internet.
- Sufficient disk space and a tested backup destination controlled by the company.

## Install

From the repository root:

1. Copy the environment template:

   ```bash
   cp deploy/self-hosted/.env.example deploy/self-hosted/.env
   chmod 600 deploy/self-hosted/.env
   ```

2. Generate a database password and a separate application signing secret:

   ```bash
   openssl rand -hex 32
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

3. Put the first value into `POSTGRES_PASSWORD` and the matching URL-encoded value in `DATABASE_URL`. The example uses a hexadecimal password, which is safe to place directly in the URL. Put the second value in `SECRET_KEY`. Do not reuse either value elsewhere.

4. Replace `nova.example.com` in `FRONTEND_BASE_URL` and `CORS_ORIGINS` with the company's HTTPS origin. Keep `.env` private and never commit it.

5. Build and start:

   ```bash
   docker compose --env-file deploy/self-hosted/.env -f deploy/self-hosted/compose.yaml up -d --build
   ```

6. Check service health:

   ```bash
   docker compose --env-file deploy/self-hosted/.env -f deploy/self-hosted/compose.yaml ps
   docker compose --env-file deploy/self-hosted/.env -f deploy/self-hosted/compose.yaml logs --tail=100 api web
   ```

7. Configure the company's existing TLS reverse proxy to forward its HTTPS origin to `http://127.0.0.1:8080`. Preserve the `Host` header. Do not expose port 8080 directly to the public internet without TLS.

The API container applies Alembic migrations before starting. The database is not exposed on a host port.

## Backups and restore

Backups are the customer's responsibility in this initial release. Establish a schedule and store encrypted copies outside the server, under company control.

Create a logical backup:

```bash
docker compose --env-file deploy/self-hosted/.env -f deploy/self-hosted/compose.yaml exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > nova-backup.sql
```

Encrypt the backup with the company's approved encryption tool and key before copying it off the server. Test restoration periodically on a separate, isolated database before relying on a backup.

For a controlled restore, stop the API, restore into a prepared empty database, then start the API and verify application health:

```bash
docker compose --env-file deploy/self-hosted/.env -f deploy/self-hosted/compose.yaml stop api
# Decrypt the selected backup to a protected temporary file first.
docker compose --env-file deploy/self-hosted/.env -f deploy/self-hosted/compose.yaml exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"' < nova-backup.sql
docker compose --env-file deploy/self-hosted/.env -f deploy/self-hosted/compose.yaml up -d api web
```

Do not restore over the only production database without a verified recovery plan.

## Updates and rollback

- Back up the database and verify the backup before each update.
- Pull the approved NOVA release/commit, then rebuild with the same Compose command.
- Review migration notes before allowing the API container to start.
- Keep the previous release image or Git commit available for rollback. Database schema rollback is not guaranteed for every future release; restore a verified backup if a migration is not backward-compatible.
- Review logs and verify login, company selection, core procurement pages and Developer before reopening normal access.

## Security boundaries

- Use TLS at the company-controlled reverse proxy; restrict inbound ports with the host firewall.
- Keep `.env` readable only by the deployment administrator. Never put credentials in images, source code, logs or browser configuration.
- Use unique secrets per company deployment. Rotate them under a documented procedure.
- Keep the Docker host, operating system, Docker Engine, PostgreSQL image and NOVA images patched.
- Restrict Docker daemon access: membership in the Docker group is effectively root access.
- Store backups off-host, encrypted, and test restores.
- This initial package does not provide a remote management connector. NOVA Developer cannot run commands on this server.

## Optional ASI:One / NOVA Developer connection

The platform can use the existing private NOVA agent bridge for ASI:One-assisted planning when the customer deliberately configures it. Set `NOVA_AGENT_BRIDGE_URL` to the HTTPS bridge endpoint and `NOVA_AGENT_BRIDGE_TOKEN` to a private, server-side credential in the protected `.env` file. Never put this token in frontend build arguments, browser storage, screenshots or support logs.

If the bridge is not configured or returns an invalid structured plan, NOVA Developer falls back to its deterministic local planner. The bridge addition does not automatically authorize sending arbitrary company records to ASI:One. Review the company's data-sharing policy before enabling any AI feature that transmits company context.

## Current limitations

- Single-node deployment only; no high availability or automatic failover.
- No automatic encrypted backup scheduler in this release.
- No customer-side outbound management connector yet.
- No verified automated migration of an existing hosted company's data to this stack.
- Optional AI and third-party integrations need their own approved configuration. Do not send sensitive company records to an external model unless the company has explicitly enabled that data flow.
- Before production use, perform a company-specific installation, restore drill, access-control review and security assessment.
