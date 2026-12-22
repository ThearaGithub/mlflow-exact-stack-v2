#!/usr/bin/env bash
# Linux reset: same steps as "Reset Demo.bat".
# Stops both profiles and removes every named volume, Kafka data included.
set -euo pipefail
cd "$(dirname "$0")"

echo "This removes the MinIO data, the Nessie catalog, the MLflow database,"
echo "the Postgres analytics marts, the Airflow metadata, the Kafka data and all Vault state."
read -r -p "Continue with a full reset? [y/N] " answer
case "${answer,,}" in
  y|yes) ;;
  *) echo "Cancelled."; exit 0 ;;
esac

docker compose --profile modern --profile stream down -v --remove-orphans
echo
echo "Reset complete. modern_demo.sh will build a fresh lakehouse."
