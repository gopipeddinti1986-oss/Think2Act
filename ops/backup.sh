#!/bin/sh
# PGHOST, PGPORT, PGDATABASE, PGUSER and a protected PGPASSFILE identify the source.
set -eu
umask 077
: "${PGDATABASE:?Set the source database}"
dir=${1:?Choose an encrypted backup directory}
file="$dir/think2act-$(date -u +%Y%m%dT%H%M%SZ)-$$.dump"
pg_dump --no-owner --no-acl --format=custom --file="$file.partial"
pg_restore --list "$file.partial" >/dev/null
mv "$file.partial" "$file"
printf '%s\n' "$file"
