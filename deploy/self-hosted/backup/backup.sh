#!/bin/sh
set -eu
set -o pipefail

: "${PGHOST:=db}"
: "${PGPORT:=5432}"
: "${PGDATABASE:?PGDATABASE is required}"
: "${PGUSER:?PGUSER is required}"
: "${PGPASSWORD:?PGPASSWORD is required}"
: "${BACKUP_ENCRYPTION_PASSPHRASE:?BACKUP_ENCRYPTION_PASSPHRASE is required}"
: "${BACKUP_RETENTION_DAYS:=30}"

case "$BACKUP_RETENTION_DAYS" in
  ''|*[!0-9]*) echo "BACKUP_RETENTION_DAYS must be a positive integer" >&2; exit 2 ;;
esac
if [ "$BACKUP_RETENTION_DAYS" -lt 1 ] || [ "$BACKUP_RETENTION_DAYS" -gt 3650 ]; then
  echo "BACKUP_RETENTION_DAYS must be between 1 and 3650" >&2
  exit 2
fi

umask 077
mkdir -p /backups
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
target="/backups/nova-${stamp}.sql.gz.enc"
temporary="/backups/.nova-${stamp}.sql.gz.enc.tmp"
trap 'rm -f "$temporary"' EXIT HUP INT TERM

# Stream the dump through gzip and authenticated-by-passphrase encryption;
# no plaintext dump is written to the backup volume.
pg_dump --no-owner --no-acl --format=plain \
  | gzip -c \
  | openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt \
      -pass env:BACKUP_ENCRYPTION_PASSPHRASE -out "$temporary"

test -s "$temporary"
mv "$temporary" "$target"
find /backups -maxdepth 1 -type f -name 'nova-*.sql.gz.enc' \
  -mtime "+$BACKUP_RETENTION_DAYS" -delete
echo "Encrypted NOVA database backup created: $target"
