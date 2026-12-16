#!/usr/bin/env bash
# Encrypted database backup: pg_dump piped straight into age, so plaintext never touches disk.
#   BACKUP_DATABASE_URL=postgresql://... ops/backup.sh <out-file.age> <recipients-file>
# The recipients file holds PUBLIC age keys only. The matching private key stays with the owner,
# who needs it to restore (see docs/LAUNCH-ACCOUNTS.md).
set -euo pipefail

out="${1:?usage: backup.sh <out-file.age> <recipients-file>}"
recipients="${2:?usage: backup.sh <out-file.age> <recipients-file>}"
: "${BACKUP_DATABASE_URL:?BACKUP_DATABASE_URL is not set}"

if ! grep -q '^age1' "$recipients"; then
  echo "No age public key (a line starting with age1) in $recipients" >&2
  exit 1
fi

pg_dump --format=custom --no-owner --no-privileges "$BACKUP_DATABASE_URL" \
  | age --recipients-file "$recipients" --output "$out"
echo "Wrote encrypted backup: $out ($(wc -c < "$out") bytes)"
