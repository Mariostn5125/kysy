#!/bin/bash
# Build the image and start SQL Server Express on port 1434. Needs KYSY_SA_PASSWORD in the environment.
set -e
: "${KYSY_SA_PASSWORD:?set KYSY_SA_PASSWORD first}"
cd "$(dirname "$0")"
docker build -t kysy-mssql-fts .
docker rm -f kysy-mssql >/dev/null 2>&1 || true
docker run -d --name kysy-mssql -e ACCEPT_EULA=Y -e MSSQL_PID=Express -e "MSSQL_SA_PASSWORD=$KYSY_SA_PASSWORD" -p 1434:1433 --memory 2g kysy-mssql-fts
