# AGENTS.md - MLflow Exact Stack V2

Scope: this repository only. It is a standalone deliverable; do not carry its Docker/Vault instructions into other projects or import their conventions here.

Product: a working Docker demo of the professor's lakehouse diagram (paper 2310.08697), not a churn-prediction product. The churn CSVs are the test load that proves one Iceberg table serves a BI dashboard and trains a model, with MLflow binding each model to a Nessie commit. Verified on one 8 GB Windows laptop; anything untested is marked below.

There is no unit-test suite and no linter config. The Docker checks below are the test suite; run them instead of looking for `pytest` or `npm test`.

## Commands

```bash
"start.bat"        # Windows launcher: up --build, wait for UIs, ingest if the lakehouse is empty, run the DAG once, seed Superset, open tabs
"reset.bat"         # destructive: down -v on both profiles, wipes all 14 volumes
"show_sts.bat"           # temporary-credential demo against a LIVE stack
./start.sh         # Linux launcher, same steps as start.bat
./reset.sh          # Linux reset, same steps as reset.bat
./show_sts.sh            # Linux temporary-credential demo, same as show_sts.bat

docker compose --profile modern up -d --build
docker compose --profile modern config                          # 18 services / 13 volumes
docker compose --profile stream config                          # 13 services / 10 volumes (Kafka mode)
docker compose --profile modern run --rm superset-bootstrap      # re-seed charts + dashboard (idempotent)
docker compose exec -T spark spark-submit --master "local[2]" /workspace/jobs/ingest.py

# Kafka stream path (five owner topics -> five Iceberg tables)
docker compose --profile stream up -d --build kafka kafka-connect search-producer
curl http://localhost:8083/connector-plugins                   # Debezium is ready
docker compose --profile stream exec spark spark-submit --master "local[2]" \
  --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.9 /workspace/jobs/kafka_to_iceberg.py

docker compose --profile modern --profile stream down -v --remove-orphans
```

Two checks that prove more than reading files:

```bash
docker compose --profile modern exec trino trino --catalog iceberg --schema lakehouse \
  --execute 'SELECT count(*) FROM churn_features'            # 2500
docker compose --profile modern exec airflow airflow dags test churn_marts
# "extracted 10 aggregate rows", then 3/4/3 rows into the Postgres marts
```

The launcher decides whether to ingest with a different probe: `SELECT 1 FROM iceberg.lakehouse.churn_features LIMIT 1` through Trino. It does **not** compare `state/ingest_summary.json`. The ingest job appends when the table exists, so a hash mismatch would load the two batches a second time and trip the 2,000 / 2,500 row asserts.

MLflow runs are **never** automatic: Jupyter -> `notebooks/lakehouse_mlflow.ipynb` -> Run All. A fresh stack has zero runs until someone clicks it.

UIs, all bound to localhost: Trino `:8080` (no auth), Superset `:8088` (`admin`/`admin`), Airflow `:8085` (`admin`/`admin`), Streamlit `:8501`, Postgres `:5433` (`lakehouse`/`lakehouse`), MLflow `:5000`, Vault `:8200` (token `lakehouse-dev-root`), Jupyter `:8888`, MinIO `:9001` (`minioadmin`/`minioadmin`), Nessie `:19120`, Launchpad `:8070` (modern profile only), Kafka Connect REST `:8083` (stream profile only). Jupyter and MLflow have no auth; never publish these ports.
- `setup/ui_login.py` (`ui-login`, port 8070): stdlib-only portal that logs in server-side and gives the browser the session cookie for Superset (`/login/superset` -> dashboard 1), Airflow (`/login/airflow` -> `/home`) and MinIO (`/login/minio` -> `/browser`). Cookies on `localhost` are shared across ports, so the redirect lands logged in. It also proxies `/ui/` and `/v1/` to Vault and serves `/login/vault`, which fetches `cluster_name` from `v1/sys/seal-status`, writes the Vault UI localStorage token (`vault-token` + U+2603 + cluster name, policies `[]` so the production UI does not purge it) and redirects to `/ui/`. The Copy button remains for the plain `:8200` UI. `conf/superset/superset_config.py` also installs a `FLASK_APP_MUTATOR` that auto logs in `admin` on localhost unless `SUPERSET_AUTO_LOGIN=0`. It reads the same demo credentials from env as the apps, so it stays on localhost like the rest of the stack.

## Layout

- `docker-compose.yml`: 10 services / 9 volumes plain (ML core), 18 / 13 with `--profile modern`, 13 / 10 with `--profile stream` (the base services plus Kafka, Kafka Connect and the producer). Eight services carry `profiles: ["modern"]` (Trino, its creds sidecar, Postgres, Superset, `superset-bootstrap`, Airflow, Streamlit, `ui-login`) and three carry `profiles: ["stream"]` (Kafka, `kafka-connect`, producer), so plain `up` omits them on purpose; the launcher passes `modern`. Combine both profiles only if memory allows, since `--profile stream` alone has no Trino.
- `jobs/ingest.py`: two batches -> two Nessie commits (2,000 then 2,500 rows, asserted). `jobs/make_data.py` regenerates the CSVs; `state/ingest_summary.json` holds the last commit hashes. `start.bat` runs it when `iceberg.lakehouse.churn_features` is missing, never when the table already exists, so a reset no longer leaves every Trino dashboard on an empty lakehouse.
- Never restore the committed `state/ingest_summary.json` against a fresh Nessie (for example `git checkout -- state/ingest_summary.json`): notebook cell 3 reads that file for time travel, so the old hashes fail with `Commit '<hash>' not found`. A fresh ingest rewrites the file with the live hashes; after a reset run the launcher, and keep the rewritten file while that stack is up.
- Modern profile code: `conf/trino/` (`config.properties`, `jvm.config`, `node.properties`, `catalog/{iceberg,postgresql}.properties`), `conf/superset/superset_config.py`, `dags/churn_marts.py`, `apps/streamlit/app.py`, `setup/postgres_init.sql`, `setup/superset_bootstrap.py`, `setup/ui_login.py` (launchpad on `:8070`). `conf/spark-defaults.conf` is shared by `spark-submit` and the Jupyter PySpark session.
- Identity code: `setup/vault_init.sh`, `vault_fetch.sh`, `minio_provision.sh`, `temp_creds_demo.sh` plus the `vault*` / `*-creds` services.
- Stream profile: `jobs/produce_events.py` (synthetic change events for the five owners), `jobs/kafka_to_iceberg.py` (Spark micro-batch into five Iceberg tables), `Dockerfile.producer`, and the `kafka` + `kafka-connect` + `search-producer` services. Kafka runs one broker in KRaft mode, no ZooKeeper, no Vault identity. `kafka-connect` is `quay.io/debezium/connect:3.0.8.Final` (Debezium 3.0.8 bundles the Postgres/MySQL/Mongo connectors) with REST on `:8083`; it has no volume because connector state lives in Kafka topics.
- MLflow assistant: `setup/enable_mlflow_assistant.py` is copied into the image and patches the loopback check at build time. It needs a host Ollama with the model pulled; it is a beta extra outside the demo path, and the patch fails the build on an MLflow version bump.
- Docs: `README.md` (reference, has all ten screenshots and the optional assistant steps), `START HERE.md` (setup), `assets/screenshots/` (ten live screenshots taken 2026-12-22), `assets/logos/` (15 stack logos used on the slides), and `presentation/` with `Presentation_Script.md` (speaker notes, live demo route, Q&A), `MLflow_Exact_Stack_V2_Presentation.pptx` (twelve slides: title, flow explainer, all stacks, recipe, modern four, MLflow, identity + expiry, stream, screenshots, target drawings, demo, Q&A), the two target drawings `architecture-Microservices and source databases.drawio.png` + `architecture-Production architecture.drawio.png`, `Lakehouse_Explainer.png`, and `1. Introduction to PRISM.pptx` (the paper intro, not part of the demo). `STS&Vault.pptx` and `STS&Vault_Script.md` were merged into that one deck and deleted.

## Architecture

CSV -> Spark ingest -> Parquet + Iceberg in MinIO -> Nessie commits -> the same table read by Trino (Superset, Streamlit, and Airflow writing Postgres marts) and by Spark (Jupyter -> MLflow). Vault gives each consumer its own AppRole, its own KV path and its own bucket-scoped MinIO key.

Pins: Spark 3.5.9, Iceberg 1.11.0, Nessie 0.109.0, MLflow 3.17.2, Superset 4.1.2, Airflow 2.10.5 (`Dockerfile.airflow`), Vault 2.2.2, `postgres:16-alpine`, Trino 484 by digest, Debezium Connect 3.0.8.Final (built on Kafka 3.9.0, matching the 3.9.1 broker), plus MinIO/aws-cli digests. The MLflow assistant patch is tied to 3.17.2 and fails the build on a version bump.

The two `architecture-*.drawio.png` files are the wider Autofik search target (Elasticsearch, Spring Boot search API and indexer, Traefik, RabbitMQ, K3s, Prometheus/cAdvisor/Grafana, five live source databases). This repo runs the data-warehouse band only: Debezium/Kafka Connect -> Kafka -> Spark -> Iceberg -> MinIO -> Trino, plus Superset, Streamlit, Airflow marts and MLflow. Never describe the search side or the monitoring stack as running.

## Rules that will bite

- The stream profile is a separate memory mode: Kafka adds ~0.45 GB and the Spark streaming driver another ~0.7 GB. Stop MLflow (`docker stop lakehouse-exact-mlflow-1`) before the stream job on this laptop. Kafka keeps its data in the `kafka-data` volume. The stream services build on the base stack (Nessie, MinIO, Vault, Spark), so start the stack with `start.bat` first; `up -d kafka kafka-connect search-producer` alone does not start those. `down` without `--profile stream` leaves the Kafka containers running, and `down -v` without it keeps `kafka-data`; the reset and stop commands therefore name both profiles.
- `kafka_to_iceberg.py` runs in the foreground (`awaitTermination`) and commits every 15 seconds; it does not exit on its own. Stop it with Ctrl+C. Progress is checkpointed under `/workspace/state/checkpoints/kafka_to_iceberg` (that path is gitignored), so a restart resumes rather than replaying. Trino is not in the stream profile, so reading the event tables needs the modern profile too.
- Debezium's entrypoint overrides several `CONNECT_` vars from bare ones: set `BOOTSTRAP_SERVERS`, `GROUP_ID`, `CONFIG_STORAGE_TOPIC`, `OFFSET_STORAGE_TOPIC`, `STATUS_STORAGE_TOPIC`, `REST_HOST_NAME`, `ADVERTISED_HOST_NAME`, `HEAP_OPTS` bare, and replication factors as `CONNECT_*_REPLICATION_FACTOR=1` (the single broker rejects the default 3). Default Debezium topics are `<topic.prefix>.<schema>.<table>`, not the five bare owner names, so route them with RegexRouter or change `SOURCES`. `kafka_to_iceberg.py` normalizes both shapes: `source` from the Kafka topic, Debezium `c`/`u`/`d`/`r` mapped to `I`/`U`/`D`/`I`, `record_id` from `record_id`/`id`/`_id` in `after` then `before` then the Kafka key, `payload` from `after` then `before` (MongoDB `after` is a JSON string; its deletes have null `before` and `after` so payload is null and `record_id` comes from key `{"id":"..."}`), `event_ts` from `ts_ms`, and `event_id` from `topic-partition-offset`; the flat producer fields still take precedence. MySQL emits DDL events with no `op`, so they are filtered out. MongoDB needs a replica set, `mongodb.connection.string` with `?replicaSet=rs0`, `database.include.list` and `collection.include.list`, and no schema history topic. All five owner topics must exist before the Spark job starts, because the Kafka source fails with `UnknownTopicOrPartitionException` if any subscribed topic is missing; starting `search-producer` once creates them.
- The Kafka connector comes from `--packages` at submit time, so the first run needs Maven and takes about a minute. The jars are cached in the container's Ivy cache afterwards. `spark-defaults.conf` is unchanged, so the notebook and `ingest.py` do not pay that cost.
- `.bat` files must stay **CRLF + ASCII**. The three `.sh` launchers at the repo root and the `setup/*.sh` files are mounted into Linux containers or run on Linux hosts, so they must stay **LF** and executable (`.gitattributes` enforces LF). Check with Python byte counts, not `grep -c $'\r'`.
- `depends_on` is load-bearing: `vault` -> `vault-init` -> `minio-provision` -> `*-creds` -> consumers. `vault-init` is the only container holding the root token and exits before any consumer starts.
- Vault is **dev mode** (in-memory): `restart vault` empties it. `vault-init` restores each key from the `s3seed` volume instead of rotating, which keeps running MinIO users valid. Keys only rotate when `s3seed` is deleted, and then consumers must be recreated (`up -d --force-recreate nessie mlflow`).
- KV v2 policy paths are resolved relative to the mount (`secret/data/<path>`). A doubled `secret/data/secret/...` once rendered **empty** keys while the sidecar still exited 0; `vault_fetch.sh` now aborts on an empty read.
- Nessie needs dotted Quarkus properties through `env "nessie.catalog.secrets.access-key.name=..."` because a shell cannot export dotted names. In compose, shell variables need `$$VAR` or Compose interpolates first.
- MinIO refuses a service-account expiry under 15 minutes (`invalid service account expiration`); `temp_creds_demo.sh` defaults to 20.
- Memory tuning is deliberate: Spark driver 768 MB, Nessie 512 MB heap + 32 MB cache, MLflow `--workers=1`, Trino heap 1100 MB (`conf/trino/jvm.config`), Kafka heap 384 MB, Kafka Connect heap 512 MB (`HEAP_OPTS`), WSL capped at 6 GB. MLflow is the heaviest container (about 1.7 GB with the modern profile up); stop it when only the BI path is needed.
- MLflow tracking store is `sqlite:///mlflow.db` inside the container's `/mlflow`, artifacts go to the `mlflow` bucket, champion is `models:/churn_classifier@champion`. V2 logs `training_nessie_commit`; V1 used `training_snapshot_id` - never cross-copy.
- On Git Bash, prefix `MSYS_NO_PATHCONV=1` for `docker exec`/`cp` with container paths (`/workspace/...`, `/temp-creds-demo.sh`). `findstr /x` never matches `docker compose ps` output; use plain `findstr <name>`.

## Modern profile traps

- The Trino image looks for `/usr/lib/trino/etc`, not `/etc/trino`; the bind mount must point there or it restart-loops with `etc directory is missing`.
- Trino reads Iceberg through Nessie at `http://nessie:19120/iceberg` with `iceberg.catalog.type=rest` and `fs.native-s3.enabled=true`; the S3 pair arrives as `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` from its own sidecar, and `trino-svc` is **read-only** on `warehouse`.
- Superset lives at `/app/superset` in the image. Mount the config at `/app/pythonpath/superset_config.py`; mounting anything over `/app` hides the package and every command dies with `No module named 'superset'`.
- Charts must be `viz_type: "dist_bar"`. Plain `"bar"` in 4.1 is the legacy *time-series* bar and fails at render time ("Datetime column not provided"); `"echarts_timeseries_bar"` also needs a temporal x-axis, and `contract` is categorical.
- A dashboard only gets its charts through the **PUT** path: `DashboardDAO.set_dash_metadata` rebuilds `dashboard.slices` from `json_metadata.positions[*].meta.chartId`. Sending only `position_json` renders the layout with "There is no chart definition associated with this component". Creation never attaches charts, so `superset_bootstrap.py` creates and then PUTs.
- Superset's API needs a session cookie plus `X-CSRFToken`, and list endpoints take rison: `?q=(page_size:100)`, not `=`. Chart creation wants `datasource_id` + `datasource_type`, not `datasource`.
- The Airflow image's entrypoint is the `airflow` CLI, so a shell step must replace it (`entrypoint: ["/bin/bash", "-c"]`), or `airflow /bin/bash -c ...` is parsed as an unknown subcommand. On SQLite the default 120 s gunicorn-master timeout kills the webserver on a cold start; `AIRFLOW__WEBSERVER__WEB_SERVER_MASTER_TIMEOUT=600` fixes it. Port 8793 in the logs is the scheduler's log server, not the UI. Without `AIRFLOW__WEBSERVER__SECRET_KEY` the webserver generates a random key per start, so a browser cookie from before a restart no longer verifies, the session arrives empty and the login form answers `The CSRF session token is missing`; the compose file now pins `${AIRFLOW_SECRET_KEY:-lakehouse-dev-airflow-secret}`. A recreated container also finds `airflow-webserver.pid` on the `airflow-data` volume and refuses to start (`Already running on PID ...`), so the command removes the stale pid files first.
- The ETL DAG writes `mart_churn_by_contract`, `..._tenure_group`, `..._internet_service` into Postgres; Superset reaches them through the `Marts Postgres` connection and the lake through `Lakehouse Trino`. `superset_bootstrap.py` checks `to_regclass('public.mart_churn_by_contract')` before adding the fourth chart: on a fresh stack the DAG has not run, so the seed skips that dataset and chart with a message instead of failing with 422. Both launchers run `airflow dags test churn_marts` once before the seed, which creates the marts and gives the dashboard all four charts. Trino is 484; the deck says 484, and the docs now match it.

## Docs and decks

- The deck is **one PowerPoint file with twelve slides**: 1 title, 2 flow explainer (`Lakehouse_Explainer.png`), 3 all-stacks poster (`01 - ALL STACKS`, five lanes, both target drawings and ten screenshots), 4 six-piece recipe with Vault as the seventh, 5 the modern four, 6 MLflow, 7 identity + expiry, 8 optional stream, 9 ten live screenshots, 10 target-vs-built drawings, 11 live demo route, 12 Q&A + close. Every slide carries a section label and page number; renumber both when inserting or removing a slide.
- Slide 1 puts `assets/rupp_logo.png`, `fe_logo.png` and `dse_logo.png` top right. Stack slides use the square PNGs in `assets/logos/` (`minio`, `iceberg`, `nessie`, `spark`, `jupyter`, `mlflow`, `trino`, `superset`, `airflow`, `streamlit`, `postgres`, `vault`, `kafka`, `debezium`, `mongodb`). Keep logos off dense text; put them in card corners or empty space.
- Do not paste real commit hashes into the deck; slide 6 uses `<training-hash>` / `<current-hash>` slots, so a reset does not invalidate it. Read live hashes from the notebook or MLflow.
- Edit `.pptx` with python-pptx (1.0.2; in a venv if the system Python is externally managed). LibreOffice is installed on this Linux machine (`libreoffice --headless --convert-to pdf`, then `pdftoppm`) and was used to render the twelve-slide deck for a layout check on 2026-12-22. PowerPoint itself was not opened here.
- PowerPoint keeps a `~$<name>.pptx` lock while the deck is open, and a write then fails with `Device or resource busy`. Close PowerPoint first. `~*` is gitignored, so the lock file never shows in `git status`.

## Service-to-service identity (what the teacher asked for)

Built: dev-mode Vault, one AppRole + one read-only KV path + one bucket-scoped MinIO user per consumer (`nessie-svc` rw on `warehouse`, `mlflow-svc` rw on `mlflow`, `trino-svc` ro on `warehouse`), plus `*-creds` sidecars that render only their own key. `show_sts.bat` / `temp_creds_demo.sh` exchange a service identity for a MinIO service account with an expiry that cannot exceed its parent's rights, then revoke it.

Not built, so never describe it as existing: rotation, revocation beyond the demo, dynamic secrets, mTLS, orchestrator-delivered credentials. The MinIO root pair serves only `minio`/`minio-init`.

## Do not delete, do not restore

Keep `setup/vault_init.sh`, `vault_fetch.sh`, `minio_provision.sh`, `temp_creds_demo.sh`, `superset_bootstrap.py`, `conf/trino/`, `conf/superset/`, `dags/churn_marts.py`, `apps/streamlit/app.py`, `show_sts.bat` and the `vault*`/`*-creds` services: they implement the requested Vault work and the four tools. If a task seems to require removing them, stop and ask; a stale clone can make them look absent, so check `git show origin/main:<path>` first.

The Dremio + Tableau branch was removed on purpose on 2026-12-10 (owner's decision). Do not restore `Start Demo.bat`, `Tableau_Churn_Dashboard.twb`, `Tableau Driver/`, `setup/dremio_*.ps1` or a `dremio` profile. The deck, the script and `presentation/Lakehouse_Explainer.png` now all say Trino/Superset, with Airflow, Streamlit and Vault shown in the explainer. The separate `STS&Vault` deck was merged into the one twelve-slide deck on 2026-12-22; do not recreate it as a second deck.

Do not auto-run the notebook and do not build a landing page: both were considered and rejected.

## Verification

Verification means running it. Checked on 2026-12-10 with `--profile modern` up:

- `docker compose --profile modern config` passes.
- Core endpoints answer: MLflow `/health`, Jupyter `/api`, Nessie `/api/v2/trees/main`, MinIO `/minio/health/live`, Vault `/v1/sys/health`.
- Trino returns 2500 rows from `iceberg.lakehouse.churn_features` and federates: `SELECT count(*) FROM postgresql.public.mart_churn_by_contract` -> 3.
- Superset has 2 connections, 2 datasets, 4 charts; `POST /api/v1/chart/data` returns rows for each, and the dashboard renders all four in a browser (no error cards) - that is where `assets/*.png` came from.
- Airflow `airflow dags test churn_marts` loads 3/4/3 rows; `/health` is 200 and `/` redirects. After the 2026-12-12 fix a cookie issued before `docker compose restart airflow` still logs in.
- Streamlit `/_stcore/health` answers 200 and its own Trino connection returns 2500 rows.
- Nessie `main` matches `state/ingest_summary.json` after ingestion.
- The five Vault/identity one-shots (`vault-init`, `minio-provision`, `nessie-creds`, `mlflow-creds`, `trino-creds`) exit 0; each AppRole reads only its own path (403 elsewhere or on write); each MinIO user reaches only its own bucket; `temp_creds_demo.sh` issues, proves scoping, revokes.
- A second `up` duplicates neither users, datasets, charts nor the dashboard.
- MLflow shows 2 runs (`rf-100` better, ~0.80 ROC AUC) and `@champion` on version 1.
- Checked on 2026-12-12 with `--profile stream`: Kafka comes up healthy, the producer emits, the Spark job creates `sos_events`, `garage_events`, `booking_events`, `billing_events`, `subscription_events`, and Trino reads them (36 and 41 rows on the first check, growing). MLflow was stopped to make room for the streaming driver.
- 2026-12-16: `docker compose --profile stream config` passes with the `kafka-connect` service (13 services / 10 volumes). `kafka` + `kafka-connect` come up healthy; `GET http://localhost:8083/connector-plugins` returns `MySqlConnector` and `PostgresConnector`; `GET /connectors` returns `[]`.
- 2026-12-16 end-to-end Debezium test: temporary `postgres:16-alpine` container `source-postgres` with `wal_level=logical` on the Compose network; registered `sos-postgres` (PostgresConnector, `pgoutput`, `public.cases`, RegexRouter to topic `sos`); connector and task `RUNNING`; snapshot `r`, insert `c`, update `u`, delete `d` and a later live insert all arrived in `sos` and were written by `kafka_to_iceberg.py` to `nessie.lakehouse.sos_events`. Trino returned 5 rows with `op` values `I`, `U` and `D`, record ids `1`, `2` and `3`, JSON payloads, and event ids `sos-0-0`, `sos-0-1`, `sos-0-2`, `sos-0-3` and `sos-0-5`. MLflow was stopped and restarted; temp Postgres, connector and stream containers were removed afterwards. The job first failed with `UnknownTopicOrPartitionException` because only `sos` existed; creating the other four topics fixed it (so the docs now state all five must exist).
- 2026-12-16 MySQL and MongoDB end-to-end tests: temporary `mysql:8.0` (`source-mysql`, server id 1, ROW binlog, FULL row image, `sos.cases`) with connector `garage-mysql` (`MySqlConnector`, RegexRouter to `garage`) and temporary `mongo:7.0` (`source-mongo`, replica set `rs0`, `sos.cases`) with connector `booking-mongo` (`MongoDbConnector`, RegexRouter to `booking`), both `RUNNING` alongside each other. Snapshot, insert, update, delete and a later live insert were written by `kafka_to_iceberg.py` to `nessie.lakehouse.garage_events` and `booking_events`, 5 rows each, read back through Trino. MySQL DDL events were dropped by the `op` filter. MongoDB delete came back with null payload and `record_id` `2` recovered from the key `{"id":"2"}`, which is why the key fallback and nested `_id` lookup were added to the job before this run. Connectors and temporary databases, Kafka and Kafka Connect containers were removed; MLflow and Airflow were restarted; modern profile left running.

- 2026-12-22 Linux run (Ubuntu 26.04, Docker Engine 29.1.3, Docker Compose 2.40.3): a cold start from no volumes (`down -v`, then `bash ./start.sh`; `./start.sh` fails on this NTFS mount and `bash` is needed there) took about 90 s with images cached. All endpoints answered 200 (MLflow, MinIO, Vault, Jupyter, Trino, Superset, Airflow, Streamlit); ingest loaded 2,000 then 2,500 rows; `churn_marts` loaded 3/4/3 rows; the Superset seed created 4 charts and dashboard id 1; Trino returned 2500 and the federated query returned 2500 and 3. `GET /v1/info` reports Trino 484 (the docs wrongly said 476 before this run). The first cold start exposed a real bug: the seed ran before the DAG, so the mart table did not exist and the API answered 422. `superset_bootstrap.py` now checks `to_regclass('public.mart_churn_by_contract')` and skips the mart chart with a message if the table is missing; both launchers now run `airflow dags test churn_marts` before the seed. Both paths were tested on the live stack: seed before the DAG gave `charts: [1, 2, 3]`, and seed after the DAG gave `charts: [1, 2, 3, 4]`. On an earlier core-only run the same day, the notebook (output to container `/tmp`, repo notebook untouched) produced `rf-100` AUC 0.799 and `rf-300` AUC 0.785 and `champion` on version 1.

- 2026-12-22 launchpad check (same Linux stack): `ui-login` (port 8070, modern profile) serves the portal (`GET /` 200); `/login/superset`, `/login/airflow` and `/login/minio` each answer 302 with a `Set-Cookie`, and with that cookie `/superset/dashboard/1/`, `/home` and `/api/v1/buckets` answer 200 without a login page. Since the auto-login additions: `http://localhost:8088/superset/dashboard/1/` loads directly as `Lakehouse Admin` with no session cookie sent, and `http://localhost:8070/login/vault` lands on the Vault cluster dashboard with no login form (verified in the in-app browser). Vault's `/ui/` requires `Accept-Encoding: gzip` to return its HTML body; the proxy forces it. Browser-level rendering of the portal index itself was not viewed.

Known-unverified, do not claim otherwise: the stream profile was not re-run on Linux (config only, and Kafka data was not started); no 16 GB machine has been tested; the twelve-slide deck was rendered with LibreOffice and viewed as PNGs but never opened in PowerPoint; Debezium was tested only with temporary PostgreSQL, MySQL and MongoDB databases, one table each, routed to `sos`, `garage` and `booking`; `billing` and `subscription` connectors, multiple tables per database, and MySQL/MongoDB authentication, SSL or production security were not tested.

Behaviour changes must update `README.md`, `START HERE.md`, `presentation/Presentation_Script.md` and this file together. Each slide's speaker notes in `MLflow_Exact_Stack_V2_Presentation.pptx` must repeat that slide's section of `Presentation_Script.md`; the identity and credential-expiry paragraphs are pinned to `temp_creds_demo.sh`: change both or neither.

## Git and docs

- `git pull --ff-only` before editing; rebase if a push is rejected. **Never force-push `main`.**
- **No AI attribution**: no `Co-Authored-By`, no "Generated with", no emoji signature.
- Every push to `main` runs `.github/workflows/telegram-commit.yml`, which posts the commit body to the team's Telegram group: keep bodies short. Test the bot with `telegram-send.yml` (`workflow_dispatch`, `message` input), never with a throwaway commit.
- `.env` is untracked (MinIO root pair, port and model overrides). `notebooks/lakehouse_mlflow.ipynb` and `state/ingest_summary.json` change on every run; commit that churn only when intentional.
- Public repo: `https://github.com/ThearaGithub/mlflow-exact-stack-v2`.
- The owner dislikes em dashes and AI-sounding prose in these docs; write plain sentences and keep new text free of em dashes.
