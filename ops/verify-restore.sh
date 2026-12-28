#!/bin/sh
# Point PGHOST and PGUSER at an isolated test cluster with database creation privileges.
set -eu
archive=${1:?Specify a trusted backup}
db="restore_check_$(date -u +%Y%m%d%H%M%S)_$$"
createdb "$db"
trap 'dropdb "$db"' EXIT
pg_restore --exit-on-error --no-owner --no-acl --single-transaction --dbname="$db" "$archive"
psql -X -v ON_ERROR_STOP=1 --dbname="$db" -c 'SELECT version_num FROM alembic_version; SELECT count(session_version) FROM users; SELECT count(*) FROM job_applications;'
echo "Restore verified"
