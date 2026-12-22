# AGENTS.md - MLflow Exact Stack V2

Scope: this repository only. It is a standalone deliverable; do not carry its Docker or Vault conventions into other projects.

Product: a working Docker demo of the professor's lakehouse diagram (paper 2310.08697), not a churn-prediction product. The churn CSVs are test data that prove one Iceberg table serves a BI dashboard and trains a model, with MLflow binding each model to a Nessie commit.

There is no unit-test suite and no linter. The Docker checks below are the test suite; do not look for `pytest` or `npm test`.

## Commands

```bash
bash ./start.sh       # Linux launcher; use bash on this NTFS checkout
"start.bat"           # Windows launcher
bash ./reset.sh       # destructive: both profiles, all 14 volumes
"reset.bat"
bash ./show_sts.sh    # 20-minute temporary-credential demo, live stack
"show_sts.bat"

docker compose --profile modern up -d --build
docker compose --profile modern config            # 18 services / 13 volumes
docker compose --profile stream config            # 13 services / 10 volumes
docker compose --profile modern run --rm superset-bootstrap
docker compose --profile modern exec -T spark spark-submit --master "local[2]" /workspace/jobs/ingest.py

# Stream profile: Kafka -> Spark micro-batch -> five Iceberg tables
docker compose --profile stream up -d --build kafka kafka-connect search-producer
docker compose --profile stream exec spark spark-submit --master "local[2]" \
  --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.9 /workspace/jobs/kafka_to_iceberg.py

docker compose --profile modern --profile stream down -v --remove-orphans
```

Launchers start the modern profile, wait for UIs, ingest if the table is missing, run `churn_marts` once, seed Superset, and open UIs. The ingest probe is `SELECT 1 FROM iceberg.lakehouse.churn_features LIMIT 1` through Trino; it does not compare `state/ingest_summary.json`.

```bash
docker compose --profile modern exec -T trino trino --catalog iceberg --schema lakehouse \
  --execute 'SELECT count(*) FROM churn_features'       # 2500
docker compose --profile modern exec -T airflow airflow dags test churn_marts
# "extracted 10 aggregate rows", then 3/4/3 rows into the Postgres marts
```

MLflow runs are never automatic: Jupyter -> `notebooks/lakehouse_mlflow.ipynb` -> Run All. A fresh stack has zero runs until that is clicked.

Localhost ports: launchpad `8070`, Trino `8080`, Superset `8088` (`admin`/`admin`), Airflow `8085` (`admin`/`admin`), Streamlit `8501`, MLflow `5000`, Jupyter `8888`, MinIO `9001` (`minioadmin`/`minioadmin`), Vault `8200` (token `lakehouse-dev-root`), Nessie `19120`, Postgres `5433` (`lakehouse`/`lakehouse`), Kafka Connect `8083` (stream profile only). Jupyter and MLflow have no auth. Never publish these ports.

`ui-login` (`:8070`) logs in server-side and redirects; localhost cookies are shared across ports, so it lands signed in. `/login/vault` proxies Vault and writes the UI localStorage token (`vault-token` + U+2603 + cluster name). Superset auto-login on localhost is disabled with `SUPERSET_AUTO_LOGIN=0`.

## Layout and architecture

- Compose has 10 base services, 8 modern-only (Trino, `trino-creds`, Postgres, Superset, `superset-bootstrap`, Airflow, Streamlit, `ui-login`), and 3 stream-only (Kafka, `kafka-connect`, `search-producer`). Plain `up` omits modern and stream on purpose.
- Data path: CSV -> Spark ingest -> Parquet + Iceberg in MinIO -> Nessie commits -> the same table read by Trino (Superset, Streamlit, Airflow -> Postgres marts) and Spark (Jupyter -> MLflow). Vault gives each consumer its own AppRole, read-only KV path, and bucket-scoped MinIO key.
- `jobs/ingest.py` loads two batches (2,000 then 2,500 rows, asserted) as two Nessie commits. `state/ingest_summary.json` holds the live commit hashes; notebook cell 3 reads it for time travel.
- `jobs/make_data.py` regenerates the CSVs. `dags/churn_marts.py` writes `mart_churn_by_contract`, `..._tenure_group`, `..._internet_service`. `conf/spark-defaults.conf` is shared by `spark-submit` and Jupyter.
- Stream profile: `jobs/produce_events.py` emits synthetic events for five owners; `jobs/kafka_to_iceberg.py` writes `sos_events`, `garage_events`, `booking_events`, `billing_events`, `subscription_events`. Kafka is one KRaft broker; `kafka-connect` is Debezium 3.0.8.Final with REST on `:8083` and no volume.
- Pins live in `docker-compose.yml` and `Dockerfile*`: Spark 3.5.9, Iceberg 1.11.0, Nessie 0.109.0, MLflow 3.17.2, Superset 4.1.2, Airflow 2.10.5, Vault 2.2.2, Postgres 16, Kafka 3.9.1. Trino is pinned by digest and reports 484.
- `setup/enable_mlflow_assistant.py` patches MLflow 3.17.2's loopback check at build time. It needs host Ollama; the patch fails the build on an MLflow version bump. It is a beta extra outside the demo path.
- The two `presentation/architecture-*.drawio.png` drawings are the wider Autofik target (Elasticsearch, Spring Boot search API/indexer, Traefik, RabbitMQ, K3s, Prometheus/cAdvisor/Grafana, five source databases). This repo runs the data-warehouse band only. Never describe the search side, monitoring stack, or five real source databases as connected or running; the stream profile uses synthetic events.

## Traps that will bite

- Never restore the committed `state/ingest_summary.json` against a fresh Nessie (for example `git checkout -- state/ingest_summary.json`). Notebook cell 3 reads old hashes and fails with `Commit '<hash>' not found`. A fresh ingest rewrites the file; keep the rewritten file while that stack is up.
- Vault is dev mode and in-memory: `restart vault` empties it. `vault-init` restores keys from the `s3seed` volume so running MinIO users stay valid. Keys rotate only when `s3seed` is deleted; then recreate consumers with `up -d --force-recreate nessie mlflow`.
- `depends_on` is load-bearing: `vault` -> `vault-init` -> `minio-provision` -> `*-creds` -> consumers. The Vault root token is passed only to `vault`, `vault-init` (seeds then exits), and modern-only `ui-login`; never give it to consumers.
- KV v2 policy paths are relative to the mount, so the policy path is `secret/data/<path>`. A doubled `secret/data/secret/...` renders empty keys while the sidecar exits 0; `vault_fetch.sh` now aborts on an empty read.
- MinIO rejects service-account expiry under 15 minutes. `temp_creds_demo.sh` defaults to 20.
- The stream profile is a separate memory mode. Stop MLflow (`docker stop lakehouse-exact-mlflow-1`) before the stream job; MLflow is the heaviest container (about 1.7 GB). Start the base stack first: `up -d kafka kafka-connect search-producer` alone does not start Nessie, MinIO, Vault, or Spark. Always name both profiles for `down`; otherwise Kafka or `kafka-data` survives.
- `kafka_to_iceberg.py` stays in the foreground (`awaitTermination`) and commits every 15 seconds. Stop with Ctrl+C. Checkpoints under `/workspace/state/checkpoints/kafka_to_iceberg` let a restart resume. Trino is not in the stream profile; reading event tables needs the modern profile too.
- All five owner topics must exist before `kafka_to_iceberg.py` starts, or it fails with `UnknownTopicOrPartitionException`. Starting `search-producer` once creates them.
- Debezium's entrypoint overrides several `CONNECT_` variables from bare ones. Set `BOOTSTRAP_SERVERS`, `GROUP_ID`, `CONFIG_STORAGE_TOPIC`, `OFFSET_STORAGE_TOPIC`, `STATUS_STORAGE_TOPIC`, `REST_HOST_NAME`, `ADVERTISED_HOST_NAME`, and `HEAP_OPTS` bare, and replication factors as `CONNECT_*_REPLICATION_FACTOR=1`. Default topics are `<topic.prefix>.<schema>.<table>`; route them with RegexRouter or change `SOURCES`.
- `kafka_to_iceberg.py` normalizes both producer shapes: `source` from the Kafka topic; Debezium `c`/`u`/`d`/`r` to `I`/`U`/`D`/`I`; `record_id` from `record_id`/`id`/`_id` in `after`, then `before`, then the Kafka key; `payload` from `after` then `before`; `event_ts` from `ts_ms`; `event_id` from `topic-partition-offset`. Flat producer fields take precedence. MySQL DDL events have no `op` and are filtered out. MongoDB deletes have null `before` and `after`, so `payload` is null and `record_id` comes from key `{"id":"..."}`. MongoDB needs a replica set, `?replicaSet=rs0`, `database.include.list`, `collection.include.list`, and no schema history topic.
- The Kafka connector comes from `--packages` at submit time: first run needs Maven and takes about a minute; jars are cached afterward. `spark-defaults.conf` is unchanged, so ingest and the notebook do not pay that cost.
- MLflow tracking store is `sqlite:///mlflow.db` inside the container's `/mlflow`; artifacts go to the `mlflow` bucket; champion is `models:/churn_classifier@champion`. V2 logs `training_nessie_commit`; V1 used `training_snapshot_id`. Never cross-copy.
- `conf/trino/` must be mounted at `/usr/lib/trino/etc`, not `/etc/trino`, or Trino restart-loops with `etc directory is missing`. It reads Iceberg through Nessie at `http://nessie:19120/iceberg` (`iceberg.catalog.type=rest`, `fs.native-s3.enabled=true`); `trino-svc` is read-only on `warehouse`.
- Superset lives at `/app/superset` in the image. Mount config at `/app/pythonpath/superset_config.py`; mounting over `/app` hides the package and every command dies with `No module named 'superset'`.
- Superset charts must use `viz_type: "dist_bar"`. Plain `"bar"` is the legacy time-series bar and fails with `Datetime column not provided`; `"echarts_timeseries_bar"` also needs a temporal x-axis. A dashboard gets charts only through the PUT path: `DashboardDAO.set_dash_metadata` rebuilds `dashboard.slices` from `json_metadata.positions[*].meta.chartId`. Sending only `position_json` gives "There is no chart definition associated with this component". `superset_bootstrap.py` creates then PUTs.
- Superset's API needs a session cookie plus `X-CSRFToken`; list endpoints take rison (`?q=(page_size:100)`); chart creation wants `datasource_id` plus `datasource_type`.
- The Airflow image's entrypoint is the `airflow` CLI, so a shell step must replace it (`entrypoint: ["/bin/bash", "-c"]`). On SQLite, the default 120 s gunicorn timeout kills the webserver on cold start; `AIRFLOW__WEBSERVER__WEB_SERVER_MASTER_TIMEOUT=600` fixes it. Port 8793 in logs is the scheduler log server, not the UI.
- Airflow needs a fixed `AIRFLOW__WEBSERVER__SECRET_KEY` or browser cookies fail after restart with `The CSRF session token is missing`. A recreated container can find `airflow-webserver.pid` on `airflow-data` and refuse to start (`Already running on PID ...`); the compose command removes stale pid files first.
- `superset_bootstrap.py` checks `to_regclass('public.mart_churn_by_contract')` before adding the fourth chart. If the DAG has not run, the table is missing and the seed skips that chart to avoid a 422. Both launchers run `airflow dags test churn_marts` before the seed so all four charts exist.
- `.bat` files must stay CRLF + ASCII. Root `.sh` launchers and `setup/*.sh` are mounted into Linux containers or run on Linux and must stay LF + executable; `.gitattributes` enforces LF. Check bytes with Python, not `grep -c $'\r'`.
- On Git Bash, prefix `MSYS_NO_PATHCONV=1` for `docker exec`/`cp` with container paths. `findstr /x` never matches `docker compose ps` output; use plain `findstr <name>`.
- Memory tuning is deliberate: Spark driver 768 MB, Nessie 512 MB heap + 32 MB cache, MLflow `--workers=1`, Trino heap 1100 MB (`conf/trino/jvm.config`), Kafka heap 384 MB, Kafka Connect heap 512 MB. Stop MLflow when only the BI path is needed.

## Service identity (what the teacher asked for)

Built: dev-mode Vault, one AppRole plus one read-only KV path per consumer, one bucket-scoped MinIO user per consumer (`nessie-svc` rw on `warehouse`, `mlflow-svc` rw on `mlflow`, `trino-svc` ro on `warehouse`), and `*-creds` sidecars that render only their own key. `show_sts.*` / `temp_creds_demo.sh` exchange a service identity for a 20-minute MinIO service account, prove it cannot reach the other bucket, and revoke it.

The MinIO root pair appears only in `minio`, `minio-init`, `vault-init`, `minio-provision`, and `ui-login`; consumers use their Vault-rendered keys. Not built, so never claim otherwise: rotation, revocation beyond the demo, dynamic secrets, mTLS, orchestrator-delivered credentials.

## Docs and decks

- Main docs: `README.md` (reference, school and stack logos, ten screenshots, both drawings, optional MLflow assistant), `START HERE.md` (setup), `presentation/Presentation_Script.md` (speech, demo route, Q&A), `presentation/MLflow_Exact_Stack_V2_Presentation.pptx`, `presentation/Lakehouse_Explainer.png`. `assets/screenshots/` holds the ten live PNGs; `presentation/1. Introduction to PRISM.pptx` is the paper intro, not part of the demo.
- The deck is one PowerPoint file with 12 slides: title, flow explainer, all-stacks poster, six-piece recipe, modern four, MLflow, identity + expiry, optional stream, ten screenshots, target-vs-built drawings, live demo, Q&A. Every slide has a section label and page number; renumber both when inserting or removing a slide.
- Slide 1 puts `assets/rupp_logo.png`, `fe_logo.png`, and `dse_logo.png` top right. Stack slides use the 15 square PNGs in `assets/logos/`. Keep logos off dense text; use corners or empty space.
- Do not paste real commit hashes into the deck. Slide 6 uses `<training-hash>` and `<current-hash>` slots; read live hashes from the notebook or MLflow.
- Each slide's speaker notes must repeat that slide's section of `Presentation_Script.md`. Speaker order: Sotheara opens slides 1-4, Udomvirak covers 5-6, Sela 7, Sivchheng 8-10, all four 11-12.
- Edit `.pptx` with python-pptx (1.0.2; use a venv if system Python is externally managed). Render checks use `libreoffice --headless --convert-to pdf`, then `pdftoppm`. PowerPoint is not available here. Close PowerPoint before editing: it leaves a `~$<name>.pptx` lock that blocks writes and is gitignored.
- Behaviour changes must update `README.md`, `START HERE.md`, `presentation/Presentation_Script.md`, and this file together. The identity and credential-expiry paragraphs are pinned to `temp_creds_demo.sh`; change both or neither.
- Write plain prose, not AI-sounding text. No em dashes in these docs or in deck/script text.

## Do not delete, do not restore

Keep `setup/vault_init.sh`, `vault_fetch.sh`, `minio_provision.sh`, `temp_creds_demo.sh`, `superset_bootstrap.py`, `conf/trino/`, `conf/superset/`, `dags/churn_marts.py`, `apps/streamlit/app.py`, `show_sts.bat`, and the `vault*`/`*-creds` services: they implement the requested Vault work and modern four tools. If a task seems to require removing them, stop and ask. A stale clone can make them look absent; check `git show origin/main:<path>` first.

The Dremio + Tableau branch was removed on purpose on 2026-12-10. Do not restore `Start Demo.bat`, `Tableau_Churn_Dashboard.twb`, `Tableau Driver/`, `setup/dremio_*.ps1`, or a `dremio` profile. The deck, script, and explainer use Trino/Superset plus Airflow, Streamlit, and Vault. The separate `STS&Vault` deck and script were merged into the 12-slide deck; do not recreate a second deck.

Do not auto-run the notebook and do not build a landing page. Both were considered and rejected.

## Verification

Verification means running the live checks. With `--profile modern` up, expect all modern UIs to answer 200; Trino returns 2500; Postgres marts are 3/4/3; MLflow has 2 runs, 2 versions, 1 alias, and `@champion` on version 1; Vault lists 3 AppRoles. A second `up` must not duplicate users, datasets, charts, or the dashboard. The five Vault/identity one-shots (`vault-init`, `minio-provision`, `nessie-creds`, `mlflow-creds`, `trino-creds`) should exit 0, and `show_sts.sh` should issue, scope-check, and revoke a 20-minute key.

Known unverified, do not claim otherwise: the stream profile has not been rerun on Linux (config only, Kafka data not started); no 16 GB machine has been tested; the deck was rendered with LibreOffice but never opened in PowerPoint; Debezium was tested only with temporary Postgres, MySQL, and MongoDB databases, one table each, routed to `sos`, `garage`, and `booking`; `billing` and `subscription` connectors, multiple tables per database, and MySQL/MongoDB auth, SSL, or production security were not tested.

## Git and docs

- `git pull --ff-only` before editing; rebase if a push is rejected. Never force-push `main`.
- No AI attribution: no `Co-Authored-By`, no "Generated with", no emoji signature.
- Every push to `main` runs `.github/workflows/telegram-commit.yml`, which posts the commit message to the team's Telegram group. Keep commit bodies short. Test the bot with `telegram-send.yml` (`workflow_dispatch`, `message` input), never with a throwaway commit.
- `.env` is untracked and ignored; do not commit it. The local copy may contain legacy Dremio keys and is not required by current compose, which has defaults. `notebooks/lakehouse_mlflow.ipynb` and `state/ingest_summary.json` change on every run; commit that churn only when intentional.
- Public repo: `https://github.com/ThearaGithub/mlflow-exact-stack-v2`.
