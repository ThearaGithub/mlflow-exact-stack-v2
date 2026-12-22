#!/usr/bin/env bash
# Linux launcher: same steps as "start.bat".
# Starts the modern profile, waits for the four UIs, loads the lakehouse when it
# is empty, runs the churn_marts DAG once, seeds the Superset dashboard, and
# opens the UIs when a desktop is available.
set -euo pipefail
cd "$(dirname "$0")"

if ! docker info >/dev/null 2>&1; then
  echo "Docker is not running, or this user cannot use it."
  echo "Start Docker, and make sure this user is in the docker group, then log out and in again."
  exit 1
fi

echo "[1/6] Starting MinIO, Nessie, MLflow, Spark, Trino, Postgres, Superset, Airflow and Streamlit..."
docker compose --profile modern up -d --build

echo "[2/6] Waiting for the four new UIs..."
python3 - <<'PY'
import sys
import time
import urllib.request

urls = [
    "http://localhost:8080/v1/info",
    "http://localhost:8088/health",
    "http://localhost:8085/health",
    "http://localhost:8501/_stcore/health",
]
for url in urls:
    ok = False
    for _ in range(90):
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    ok = True
                    break
        except Exception:
            pass
        time.sleep(2)
    if not ok:
        print(f"Timed out waiting for {url}", file=sys.stderr)
        sys.exit(1)
print("Trino, Superset, Airflow and Streamlit are up.")
PY

echo "[3/6] Loading the lakehouse if it is empty..."
if ! docker compose --profile modern exec -T trino trino \
    --execute "SELECT 1 FROM iceberg.lakehouse.churn_features LIMIT 1" >/dev/null 2>&1; then
  echo "  No iceberg.lakehouse.churn_features yet, running the Spark ingest job..."
  docker compose --profile modern exec -T spark spark-submit --master "local[2]" /workspace/jobs/ingest.py
fi

echo "[4/6] Running the churn_marts DAG once to create the Postgres marts..."
docker compose --profile modern exec -T airflow airflow dags test churn_marts

echo "[5/6] Seeding the Superset dashboard..."
docker compose --profile modern run --rm superset-bootstrap

echo "[6/6] Opening the UIs..."
if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && command -v xdg-open >/dev/null 2>&1; then
  for url in \
    http://localhost:8070/ \
    http://localhost:8070/login/superset \
    http://localhost:8070/login/airflow \
    http://localhost:8070/login/minio \
    http://localhost:8501/ \
    http://localhost:5000/ \
    http://localhost:8888/ \
    http://localhost:8200/ui/ \
    http://localhost:19120/api/v2/trees/main; do
    xdg-open "$url" >/dev/null 2>&1 || true
  done
fi

echo
echo "Launchpad http://localhost:8070   one-click logins for Superset, Airflow, MinIO"
echo "Superset  http://localhost:8088   admin / admin"
echo "Airflow   http://localhost:8085   admin / admin"
echo "Streamlit http://localhost:8501"
echo "MLflow    http://localhost:5000"
echo "Jupyter   http://localhost:8888"
echo "MinIO     http://localhost:9001   minioadmin / minioadmin"
echo "Vault     http://localhost:8200   token lakehouse-dev-root"
echo "Nessie    http://localhost:19120/api/v2/trees/main"
echo "Trino     http://localhost:8080   no UI; trino CLI inside the container"
echo
echo "The DAG runs hourly; the launcher ran it once. To run it again:"
echo "  docker compose --profile modern exec airflow airflow dags test churn_marts"
