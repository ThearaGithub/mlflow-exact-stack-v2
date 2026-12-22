# Lakehouse Demo: MinIO + Iceberg + Nessie + Spark + Trino + Superset + Airflow + Streamlit + MLflow

This is the stack follow-up demo: it keeps the architecture from the
professor's drawing and uses the **actual components**:

```
Sources (CSV batches)
      |
      v
Spark ingestion job
      |
      v
MinIO (S3)  ──  Parquet data files
      |          Iceberg table metadata
      |          Nessie catalog (warehouse = s3://warehouse/)
      |
      +──────────────> Spark (local[2]) ──> JupyterLab ──> MLflow
      |
      +──────────────> Trino ──> Superset dashboard
                          |
                          +──-> Streamlit, and Airflow marts in Postgres
```

The data path is real: the table is stored in object storage, cataloged by
Nessie, and read by Spark. MLflow is the added layer that records which exact
data version each model learned from.

## Logos

School logos from the title slide:

<p>
  <img src="assets/rupp_logo.png" alt="RUPP" width="64" height="64">
  <img src="assets/fe_logo.png" alt="FE" width="64" height="64">
  <img src="assets/dse_logo.png" alt="DSE" width="64" height="64">
</p>

Stack logos used on the slides:

<p>
  <img src="assets/logos/minio.png" alt="MinIO" width="44" height="44">
  <img src="assets/logos/iceberg.png" alt="Iceberg" width="44" height="44">
  <img src="assets/logos/nessie.png" alt="Nessie" width="44" height="44">
  <img src="assets/logos/spark.png" alt="Spark" width="44" height="44">
  <img src="assets/logos/jupyter.png" alt="Jupyter" width="44" height="44">
  <img src="assets/logos/mlflow.png" alt="MLflow" width="44" height="44">
  <img src="assets/logos/trino.png" alt="Trino" width="44" height="44">
  <img src="assets/logos/superset.png" alt="Superset" width="44" height="44">
  <img src="assets/logos/airflow.png" alt="Airflow" width="44" height="44">
  <img src="assets/logos/streamlit.png" alt="Streamlit" width="44" height="44">
  <img src="assets/logos/postgres.png" alt="Postgres" width="44" height="44">
  <img src="assets/logos/vault.png" alt="Vault" width="44" height="44">
  <img src="assets/logos/kafka.png" alt="Kafka" width="44" height="44">
  <img src="assets/logos/debezium.png" alt="Debezium" width="44" height="44">
  <img src="assets/logos/mongodb.png" alt="MongoDB" width="44" height="44">
</p>

## Preview

Real screenshots of the running stack, taken from the browser on 2026-12-22.

| Launchpad: one-click logins on :8070 | Superset: 4-chart dashboard over Trino |
|---|---|
| ![Launchpad](assets/screenshots/01-launchpad.png) | ![Superset dashboard](assets/screenshots/02-superset.png) |

| Airflow: the hourly `churn_marts` DAG | Streamlit: ad-hoc questions on the same table |
|---|---|
| ![Airflow DAG](assets/screenshots/03-airflow.png) | ![Streamlit explorer](assets/screenshots/04-streamlit.png) |

| MLflow: the two training runs | JupyterLab: the notebook with saved outputs |
|---|---|
| ![MLflow runs](assets/screenshots/05-mlflow.png) | ![JupyterLab notebook](assets/screenshots/06-jupyterlab.png) |

| MinIO: the `warehouse` bucket | Vault: dashboard through the launchpad |
|---|---|
| ![MinIO console](assets/screenshots/07-minio.png) | ![Vault dashboard](assets/screenshots/08-vault.png) |

| Trino 484: cluster overview | Nessie REST API (no web UI) |
|---|---|
| ![Trino UI](assets/screenshots/10-trino.png) | ![Nessie API](assets/screenshots/09-nessie.png) |

Both target drawings are below. Full-size copies live in `presentation/`:

| Microservices and source databases (target) | Production architecture (target) |
|---|---|
| ![Microservices and source databases](presentation/architecture-Microservices%20and%20source%20databases.drawio.png) | ![Production architecture](presentation/architecture-Production%20architecture.drawio.png) |

## The modern profile

The open-source quartet the professor asked for, on the same data and the same
catalog:

| Tool | Seat | Port |
|---|---|---|
| **Trino** | SQL over Iceberg through Nessie | 8080 |
| **Superset** | dashboards in a browser | 8088 |
| **Airflow** | scheduled ETL: Iceberg → Trino → curated marts in Postgres | 8085 |
| **Streamlit** | ad-hoc questions against the same Trino tables | 8501 |
| **Launchpad** | one-click logins for Superset, Airflow, MinIO and Vault, plus links to every UI | 8070 |

```
CSV -> Spark -> Iceberg (MinIO) -> Nessie catalog
                                      |
                         +------------+------------+
                         v                         v
                  Trino (read-only)         MLflow (model + data version)
                    |        |
             Superset     Streamlit
                    ^
             Airflow hourly ETL -> Postgres marts -> Superset
```

Windows: double-click **`start.bat`** (starts Docker, brings the stack up,
waits for the four UIs, seeds Superset, opens the tabs). Manual equivalent:

```bash
docker compose --profile modern up -d --build
docker compose --profile modern exec trino trino \
  --catalog iceberg --schema lakehouse --execute 'SELECT count(*) FROM churn_features'
docker compose --profile modern exec airflow airflow dags test churn_marts
```

Logins: Superset `admin`/`admin`, Airflow `admin`/`admin`, Trino has no auth and
is reachable only on localhost. On this 8 GB laptop the modern profile is the
one to run; the ML path (Spark, Jupyter, MLflow) runs alongside it.

Why Postgres exists: Airflow should not recompute churn rates on every panel
load, and Superset needs a metadata store. One container, two databases
(`analytics` for the marts, `superset` for its own metadata).

### One-click logins

The modern profile includes a small **launchpad** at <http://localhost:8070>.
It logs the browser in to Superset, Airflow and MinIO with the demo accounts
and opens the right page: `/login/superset`, `/login/airflow`, `/login/minio`.
Vault is served through the launchpad origin (`/ui/` and `/v1/` are proxied) and
`/login/vault` seeds its browser token, so the Open Vault button lands signed in
too. The Copy button still shows the token for the plain `localhost:8200` UI.
Superset also signs in as admin automatically at `http://localhost:8088` when
`SUPERSET_AUTO_LOGIN` is not `0` (see `conf/superset/superset_config.py`). MLflow,
JupyterLab, Streamlit and Nessie need no login. The launchers open the launchpad
and the auto-login pages for you. The helper holds only the well-known demo
credentials and is for localhost use.

## What is running

| Diagram box | In this folder | Version |
|---|---|---|
| Sources | `data/churn_batch_1.csv`, `data/churn_batch_2.csv` | 2,000 + 500 rows |
| Data ingestion | `jobs/ingest.py` (Spark) | Spark 3.5.9 |
| Secrets | **Vault** dev server: one AppRole + KV path + MinIO user per service | 2.2.2 |
| S3 data lake | **MinIO**, bucket `warehouse` | `RELEASE.2026-10-23` |
| Iceberg tables | Apache Iceberg, Parquet data files | 1.11.0 |
| Catalog | **Nessie** REST catalog, RocksDB persistence | 0.109.0 |
| Compute engine (ML path) | Spark `local[2]` | 3.5.9 |
| Notebooks | JupyterLab | 4.4+ |
| Model lifecycle | **MLflow** tracking server + registry, artifacts in S3 | 3.17.2 |
| Compute engine (BI path) | **Trino**, read-only on Iceberg through Nessie | 484 |
| Dashboards | **Superset** in the browser, 4 charts | 4.1.2 |
| Scheduled ETL | **Airflow**, hourly Iceberg to Postgres marts | 2.10.5 |
| Ad-hoc UI | **Streamlit** over the same Trino tables | 8501 |
| Change capture (stream profile) | **Kafka** + **Kafka Connect** with Debezium connectors | Kafka 3.9.1, Debezium 3.0.8 |

### Vault: each service logs in as itself

Vault 2.2.2 runs in **dev mode**: in-memory store, already unsealed, fixed root
token `lakehouse-dev-root`. Only the one-shot `vault-init` container holds that
token. For each consumer it generates an S3 key pair at that service's own path
(`secret/lakehouse/s3/nessie`, `secret/lakehouse/s3/mlflow`, `secret/lakehouse/s3/trino`), writes a policy that
can read only that path, and creates an AppRole with a one-hour token TTL plus
that role's `role_id` / `secret_id` in the service's own volume.

Each consumer runs a small `*-creds` sidecar, which is the Vault image again. It
logs in through that AppRole, reads only its own secret, and renders
`S3_ACCESS_KEY` / `S3_SECRET_KEY` into a volume that only its own service mounts.
No two services share a credential, and no service ever sees the root token.

The storage side matches. `minio-provision` (the pinned MinIO image, which ships
`mc`) registers that same key pair as a MinIO user restricted to one bucket:
`nessie-svc` and `mlflow-svc` read and write their own bucket, and `trino-svc`
is **read-only** on `warehouse` - Trino only ever reads those tables, Spark is
what commits them. Each user gets a canned policy for exactly that.

```bash
docker compose logs vault-init minio-provision nessie-creds mlflow-creds trino-creds
docker compose exec vault sh -c 'VAULT_ADDR=http://127.0.0.1:8200 VAULT_TOKEN=lakehouse-dev-root vault kv get secret/lakehouse/s3/mlflow'
docker compose exec vault sh -c 'VAULT_ADDR=http://127.0.0.1:8200 VAULT_TOKEN=lakehouse-dev-root vault policy read lakehouse-s3-nessie'
```

To see the least privilege, log in as one service and try to read another
service's key or write its own:

```bash
docker compose run --rm --no-deps --entrypoint sh nessie-creds -c '
  export VAULT_ADDR=http://vault:8200
  export VAULT_TOKEN=$(vault write -field=token auth/approle/login \
    role_id="$(cat /approle/role_id)" secret_id="$(cat /approle/secret_id)")
  vault read -field=policies auth/token/lookup-self            # [default lakehouse-s3-nessie]
  vault kv get -field=access_key secret/lakehouse/s3/nessie    # allowed
  vault kv get -field=access_key secret/lakehouse/s3/mlflow    # 403
  vault kv put secret/lakehouse/s3/nessie access_key=x secret_key=y'  # 403
```

The same split holds at the bucket level: MLflow's key cannot list `warehouse`
and Nessie's cannot list `mlflow`; both answer `AccessDenied`.

That is identification and permission. The second half of service-to-service
authentication is that a credential is **temporary**: a service asks for one,
gets it with an expiry, and it dies on its own. `setup/temp_creds_demo.sh` shows
that on the live stack:

```bash
docker compose run --rm --no-deps --entrypoint sh minio-provision /temp-creds-demo.sh
```

It takes the `nessie` identity, issues a credential that expires in 20 minutes
(`TTL="30 minutes"` to change it, but MinIO refuses anything under 15), lists
`warehouse` with it, is refused on `mlflow`, and then revokes it. The root
account is used only to issue and revoke.

The sidecars also print the lease on their login (`token lease 3600s,
renewable`), so the identity itself is visibly temporary, not a stored password.

Vault UI: <http://localhost:8200>, token `lakehouse-dev-root` (set
`VAULT_DEV_ROOT_TOKEN_ID` in `.env` to change it; `VAULT_PORT` moves the port).

Two limits are deliberate. MinIO's own root login has to exist before anything
can store it, so that pair still arrives from `.env`; it is kept at
`secret/lakehouse/minio` for humans only, readable only by the root token - no
container uses it any more. And dev mode keeps secrets in memory, so they are
lost on restart and re-seeded on the next start. Rotating a live service's S3 key
is a manual sequence: remove `secret/lakehouse/s3/<service>` and that service's
file in the `s3seed` volume, run `docker compose up -d`, then recreate the
consumers (`docker compose up -d --force-recreate nessie mlflow`). Nothing
auto-rotates.

### The BI branch

Trino reads the same `iceberg.lakehouse.churn_features` table through Nessie and
serves it to Superset on 8088, to Streamlit on 8501, and to Airflow, which writes
the hourly marts into Postgres. Nothing in the BI path can write to the lake:
Trino's MinIO user is read-only, and Spark is the only writer.

Check it from the shell:

```bash
docker compose --profile modern exec trino trino   --catalog iceberg --schema lakehouse --execute 'SELECT count(*) FROM churn_features'
docker compose --profile modern exec trino trino   --execute 'SELECT * FROM postgresql.public.mart_churn_by_contract'
```

The second query is the federated one: Postgres marts and Iceberg tables in the
same statement, which is the point of putting Trino in front.

### The Kafka stream (the search-path demo)

The production drawing sends the change streams of five microservices into
Kafka, then into Iceberg. `--profile stream` adds that shape without five real
databases:

```
five owner topics -> Kafka (one broker, KRaft) -> Spark micro-batch -> five Iceberg tables
```

| Topic | Table | Owner in the drawing |
|---|---|---|
| `sos` | `sos_events` | SOS cases |
| `garage` | `garage_events` | Garage CMS |
| `booking` | `booking_events` | Booking |
| `billing` | `billing_events` | Billing |
| `subscription` | `subscription_events` | Subscription |

`jobs/produce_events.py` plays the five owners. It is synthetic on purpose: it
sends a flat event (`event_id`, `source`, `op`, `record_id`, `event_ts`,
`payload`). The Spark job also accepts the Debezium envelope, so a real
connector can replace the producer on a topic.

Start it with the base stack already running (`start.bat`). On this
laptop, stop MLflow first to free memory:

```bash
# optional on this 8 GB laptop
docker stop lakehouse-exact-mlflow-1
docker compose --profile stream up -d --build kafka kafka-connect search-producer
docker compose --profile stream exec spark spark-submit \
  --master "local[2]" \
  --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.9 \
  /workspace/jobs/kafka_to_iceberg.py
```

Each micro-batch is one Nessie commit, so the commit hash versions the event
history the same way the notebook's `training_nessie_commit` versions the
churn table. `kafka-connect` is optional here; it is needed only for the
Debezium section below.

Check it:

```bash
docker compose --profile stream exec spark spark-sql \
  -e 'SELECT source, count(*) FROM nessie.lakehouse.sos_events GROUP BY 1'
```

### Kafka Connect with Debezium

The `stream` profile also includes one Kafka Connect worker with the Debezium
3.0.8 connectors bundled (PostgreSQL, MySQL, MongoDB and others). Start it with
the broker:

```bash
docker compose --profile stream up -d --build kafka kafka-connect
curl http://localhost:8083/connector-plugins
```

The REST API is on `http://localhost:8083` (`KAFKA_CONNECT_PORT` changes the host
port). Connector configs, offsets and status live in Kafka topics, so the worker
needs no volume of its own. Its heap is capped at 512 MB for this laptop.

To capture a real PostgreSQL database, enable logical decoding on it
(`wal_level=logical`, a replication user with the right grants, `pgoutput`),
then register a connector. Example for one owner database with one table:

```bash
curl -X POST -H 'Content-Type: application/json' \
  http://localhost:8083/connectors -d '{
    "name": "sos-postgres",
    "config": {
      "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
      "database.hostname": "host.docker.internal",
      "database.port": "5432",
      "database.user": "debezium",
      "database.password": "debezium",
      "database.dbname": "sos",
      "topic.prefix": "sos",
      "table.include.list": "public.cases",
      "plugin.name": "pgoutput",
      "schema.history.internal.kafka.bootstrap.servers": "kafka:9092",
      "schema.history.internal.kafka.topic": "schema-changes.sos",
      "transforms": "route",
      "transforms.route.type": "org.apache.kafka.connect.transforms.RegexRouter",
      "transforms.route.regex": ".*",
      "transforms.route.replacement": "sos"
    }
  }'
```

The route transform puts events on the `sos` topic the Spark job already reads;
use the matching topic name (`garage`, `booking`, `billing`, `subscription`)
for each owner. Replace `host.docker.internal` with the database hostname
reachable from the Compose network.

MySQL uses `io.debezium.connector.mysql.MySqlConnector` with the same shape. The
database needs binary logging in row mode (`--server-id=1 --log-bin=mysql-bin
--binlog-format=ROW --binlog-row-image=FULL`) and a user with `SELECT, RELOAD,
SHOW DATABASES, REPLICATION SLAVE, REPLICATION CLIENT`. Replace the Postgres
keys with `database.hostname`, `database.port` (3306), `database.user`,
`database.password`, `database.include.list`, `table.include.list`,
`topic.prefix` and `schema.history.internal.kafka.bootstrap.servers` /
`schema.history.internal.kafka.topic`. MySQL also emits DDL events on the topic;
they have no `op`, so the Spark job filters them out.

MongoDB uses `io.debezium.connector.mongodb.MongoDbConnector`. The source must be
a replica set (`--replSet rs0` and `rs.initiate` for a single node). The
connection is set with `mongodb.connection.string`
(`mongodb://source-mongo:27017/?replicaSet=rs0`), and capture is scoped with
`database.include.list` and `collection.include.list` (`sos` and `sos.cases`
in the test). There is no schema history topic for MongoDB.

The Spark job subscribes to all five topics, so all five must exist before the
job starts. Starting `search-producer` once creates them; stop it afterwards if
only Debezium should feed the lakehouse. If any subscribed topic is missing, the
Kafka source fails at startup with `UnknownTopicOrPartitionException`.

`kafka_to_iceberg.py` accepts both event shapes. For Debezium events it derives
`source` from the Kafka topic, maps `c`/`u`/`d`/`r` to `I`/`U`/`D`/`I`, takes
`record_id` from `record_id`, `id` or `_id` in `after` then `before`, then from
the Kafka message key (`id`, `record_id`, `_id`), `payload` from `after` or
`before` JSON, `event_ts` from `ts_ms`, and `event_id` from
`topic-partition-offset` when `event_id` is absent. MongoDB events carry the
document as a JSON string in `after`, and a MongoDB delete has both `before` and
`after` null, so the delete payload stays null and `record_id` comes from the
key. The route transform is still required so events land on the bare owner
topic names.

Kafka costs about 0.4 GB and the Connect worker about 0.5 GB. They fit next to
the base stack, not next to the full modern profile on this 8 GB laptop. In the
drawing this row is the bottom-right `Data warehouse` path: events in, Iceberg
out, Trino and reports on top.

### The two target drawings: what is built, what is not

The two `presentation/architecture-*.drawio.png` files show the wider Autofik search
platform: mobile and admin users reach a Spring Boot search API through Traefik
and query Elasticsearch; PostgreSQL and MongoDB sources feed Debezium / Kafka
Connect, Kafka feeds a Spring Boot indexer into Elasticsearch, and a separate
analytics path takes selected Kafka events through Iceberg into MinIO or S3 and
DuckDB or Trino for admin reports, on K3s with Prometheus, cAdvisor and Grafana.

| Drawing box | In this repo |
|---|---|
| Debezium / Kafka Connect for PostgreSQL, MySQL and MongoDB | Built: `kafka-connect` in the stream profile, tested with temporary databases, one table each |
| Apache Kafka change topics | Built: `kafka`, one KRaft broker, five owner topics (`sos`, `garage`, `booking`, `billing`, `subscription`) |
| Iceberg sink / writer | Built: `jobs/kafka_to_iceberg.py` (Spark micro-batch, one Nessie commit per batch) |
| Apache Iceberg + MinIO or S3 | Built: `warehouse` bucket, Nessie catalog, Parquet data files |
| Trino and admin reports | Built: Trino, Superset, Streamlit and Airflow marts in Postgres (DuckDB is not used; Trino is the chosen engine) |
| Model lifecycle on the same table | Built: MLflow records `training_nessie_commit` for each churn model |
| Elasticsearch 8.x search index, Spring Boot search API and indexer, Traefik ingress, RabbitMQ | Not built. These are the search side of the target drawing. |
| K3s, Prometheus, cAdvisor, Grafana | Not built. This repo runs one Docker Compose stack on a laptop and has no monitoring stack. |
| Five live source databases | Not built. The repo uses two synthetic churn CSV batches and a synthetic event producer. |

The data-warehouse path (bottom band of the production drawing) is the part this
repo runs end to end. Say the rest is target design when presenting; do not
claim Elasticsearch or the Spring Boot services are running.

### Optional: the AI assistant panel (beta)

MLflow 3.17 ships an **Assistant** tab that can answer questions about the live
tracking data. Upstream it only answers clients on `127.0.0.1`, which a
Docker-published port can never be, so `Dockerfile.mlflow` runs
`setup/enable_mlflow_assistant.py` to lift that check and seed the provider.
Ollama is the backend because it needs no API key.

1. Install [Ollama](https://ollama.com) on the host and pull the model: `ollama pull qwen2.5-coder:3b`.
2. Start it so the container can reach it: `OLLAMA_HOST=0.0.0.0:11434 ollama serve`.
3. Rebuild once: `docker compose build mlflow && docker compose up -d mlflow`.
4. Open the **Assistant** tab inside an experiment page.

A different model: `MLFLOW_ASSISTANT_MODEL=qwen3.5:4b docker compose build mlflow`.

Caveats - this is a beta extra, not part of the demo path. The panel cannot save
its own settings (that route stays loopback-only), so the model is fixed at build
time. The Assistant's Bash tool runs inside the MLflow container, not on the
host. The patch is tied to MLflow 3.17.2 and fails the build loudly if a version
bump moves the code. Every evaluation run is plain MLflow; the assistant is only
for asking questions.

## Hardware reality (important)

- Host: **8.2 GB RAM** (7.6 GiB), 12 cores. The WSL VM is capped at **6 GB**
  (`memory=6GB`, `swap=4GB` in `~/.wslconfig`); the default ~3.9 GB was too
  small, and 7.4 GiB froze the host during a large image pull.
- Measured 2026-12-10 with the modern profile: MLflow 1.39 GB, Trino 0.76,
  Airflow 0.73, Nessie 0.18, MinIO 0.12, Streamlit 0.16, Superset 0.14,
  Postgres 0.04, Spark 0.10 - about **3.6 GB of containers**, host free RAM
  ~2.6 GB.
- The stack is tuned for this machine: MLflow runs with one worker, Spark uses a
  768 MB driver, Nessie a 512 MB heap and a 32 MB cache, Trino a 1100 MB heap.
- The ML path (Spark, Jupyter, MLflow) stays up next to the modern profile. The
  MLflow container is the heaviest single box: stop it when you only need the
  BI path.

## Run it

### One click (recommended)

**Start here:** open **`START HERE.md`**; it has the logins and the click order.

Double-click **`start.bat`** on Windows, or run **`./start.sh`** on
Linux. It starts the modern profile up, waits for Trino, Airflow, Superset and
Streamlit, runs the Spark ingest job if the lakehouse has no Iceberg table yet,
runs the `churn_marts` DAG once so the Postgres marts exist, seeds the Superset
dashboard, and opens the tabs:

- Launchpad: <http://localhost:8070> (one click logs you in to Superset, Airflow, MinIO and Vault)
- Superset: <http://localhost:8088> (`admin` / `admin`)
- Streamlit: <http://localhost:8501>
- Airflow: <http://localhost:8085> (`admin` / `admin`)
- MLflow: <http://localhost:5000>
- JupyterLab: <http://localhost:8888>
- MinIO console: <http://localhost:9001> (`minioadmin` / `minioadmin`)
- Nessie API: <http://localhost:19120/api/v2/trees/main>
- Vault: <http://localhost:8200> (token `lakehouse-dev-root`; dev mode)

Keeping the existing lakehouse is deliberate: the saved outputs and MLflow runs
are shown as-is, and the script does not re-run the notebook. The single-slide
deck has no commit hashes hard-coded, so a reset does not invalidate it; read
the live values from the notebook and MLflow. If MLflow has no runs yet (for
example after a reset), click Run All once. Running it again adds new runs and
moves the `champion` alias; reset first for a clean version-1 demo.

The first run downloads images and builds the Spark image (roughly 2 GB, several
minutes). Later runs are cached. `reset.bat` is the only utility, and
forced ingestion is a manual command below.

### Linux

Install Docker Engine with the Compose v2 plugin, add your user to the `docker`
group, then log out and in again. On Ubuntu:

```bash
sudo apt-get install docker.io docker-compose-v2
sudo usermod -aG docker "$USER"
```

Then run `./start.sh` from this folder. Use `./reset.sh` for a full
reset and `./show_sts.sh` for the temporary-credential demo. The scripts are the
same steps as the three `.bat` files. If the folder is on an NTFS drive or
another mount without execute permission and `./start.sh` says
`Permission denied`, run `bash ./start.sh` instead (same for the other
two scripts).

### Manual commands

```bash
# start everything
docker compose up -d --build

# create the two Iceberg versions (2,000 then 2,500 rows)
docker compose exec -T spark spark-submit --master "local[2]" /workspace/jobs/ingest.py

# optional: run the notebook headlessly (it already has outputs saved)
docker compose exec -T spark bash -lc \
  "cd /workspace && jupyter nbconvert --to notebook --execute --inplace notebooks/lakehouse_mlflow.ipynb"

# stop, keeping the data
docker compose --profile modern --profile stream down

# wipe all volumes
docker compose --profile modern --profile stream down -v
```

`start.bat` runs ingestion only when the `iceberg.lakehouse.churn_features`
table is missing, so an existing lakehouse is never loaded twice. To force a
rerun, use the `spark-submit` command above; to wipe all volumes, use the reset
command below.

## The 4-minute demo

1. **JupyterLab** — open `notebooks/lakehouse_mlflow.ipynb`. The saved outputs
   are already there; click **Run All** only if you want a live run. After a
   reset, Run All is required once and creates the two runs and v1.
   - Cell 3 shows the two Nessie commits and their row counts.
   - Cell 5 reads the same table at commit 1 (2,000 rows) and commit 2
     (2,500 rows): time travel on the exact data version.
   - Cell 7 trains `rf-100` and `rf-300`, logs metrics, the model and
     `training_nessie_commit` to MLflow.
   - Cell 9 sets the `champion` alias and loads it back through
     `models:/churn_classifier@champion`.
2. **MLflow** — experiment `churn-lakehouse-exact-stack`:
   - open either run → **Parameters** → `training_nessie_commit`
   - **Metrics** → compare `roc_auc` (≈0.799 vs ≈0.785)
   - **Artifacts** → `model/` and `plots/churn_by_contract.png`
   - **Models** → `churn_classifier` → versions 1/2 and the `champion` alias
3. **MinIO** — bucket `warehouse` → `lakehouse/churn_features_<uuid>/`:
   - `data/*.parquet` — the actual table data
   - `metadata/*.metadata.json` — Iceberg metadata (the current snapshot)
4. **Nessie** — `http://localhost:19120/api/v2/trees/main` shows the current
   commit hash. That hash is what MLflow logged.
5. **Trino** — `http://localhost:8080` is SQL over the same Iceberg table with
   no Spark session: `SELECT count(*) FROM iceberg.lakehouse.churn_features;`
   returns 2500. The federated query
   `SELECT * FROM postgresql.public.mart_churn_by_contract;` shows Postgres and
   Iceberg in one statement.
6. **Superset** — `http://localhost:8088` (`admin` / `admin`) → **Churn
   Dashboard (Trino)**: churn rate by contract, by tenure group and by internet
   service, all served by Trino from the same table.
7. **Airflow** — `http://localhost:8085` (`admin` / `admin`) → DAG
   `churn_marts`, hourly: reads Trino, writes the three Postgres marts Superset
   shows.

### The Nessie nuance (say this if asked)

Nessie deliberately returns **only the Iceberg snapshot that belongs to the
current Nessie commit**. It keeps the Git-like history itself, so time travel is
done with the Nessie commit hash:

```sql
SELECT * FROM nessie.lakehouse.`churn_features#<commit-hash>`;
```

That is why the MLflow parameter is `training_nessie_commit`, not an old
`training_snapshot_id`. The data version is still exact and reproducible; the
version handle is the catalog commit.

## Reset

Double-click **`reset.bat`** on Windows, or run **`./reset.sh`** on
Linux. On a shell, run:

```bash
docker compose --profile modern --profile stream down -v
```

Both profiles are named on purpose: a plain `--profile modern down` leaves the
Kafka containers running and keeps the `kafka-data` volume.

This removes the MinIO data, the Nessie RocksDB store, the MLflow database and
its S3 artifacts, the Postgres marts, the Airflow metadata, the Kafka data and
the seven Vault volumes (`approle-nessie`, `approle-mlflow`, `approle-trino`, `s3-creds-nessie`,
`s3-creds-mlflow`, `s3-creds-trino`, `s3seed`); a stack created before these
volumes existed can also leave an unused `vault-creds` volume, which `down -v`
removes; Vault is in-memory and starts empty anyway. The notebook's saved
outputs stay in the file. `start.bat` reloads the data; click Run All once
after the reset to recreate the two runs and v1. A reset creates new Nessie
commit hashes; the deck has no hard-coded hashes, so it stays valid - read the
live values from the notebook or MLflow (the row counts and metrics are deterministic).
Superset's dashboard is re-seeded by `superset-bootstrap` on the next start.

## Troubleshooting

- **`docker compose` cannot connect** - `start.bat` starts Docker
  Desktop if it is installed. If it still fails, open Docker Desktop, wait for
  the engine, and run it again.
- **S3 access breaks after restarting Vault** — Vault keeps its store in memory, so
  `docker compose restart vault` empties it. `vault-init` restores the same keys from
  the `s3seed` volume on the next `up`, and running services keep working meanwhile.
  If that volume was deleted the keys rotate, so recreate the consumers:
  `docker compose up -d --force-recreate nessie mlflow`.
- **Airflow login says `The CSRF session token is missing`** - the webserver needs a
  fixed `AIRFLOW__WEBSERVER__SECRET_KEY` (the compose file sets
  `AIRFLOW_SECRET_KEY` or a dev default). If you hit it, reload the login page
  once so the browser replaces its stale session cookie, then sign in again.
- **Port already in use** - change `MLFLOW_PORT`, `JUPYTER_PORT`, `MINIO_API_PORT`,
  `MINIO_CONSOLE_PORT`, `NESSIE_PORT`, `VAULT_PORT`, `SUPERSET_PORT`,
  `AIRFLOW_PORT`, `STREAMLIT_PORT`, `TRINO_PORT` or `PG_PORT` in a `.env` file
  next to `docker-compose.yml`.
- **Notebook says `state/ingest_summary.json` is missing** - run the manual
  `spark-submit` command above. `start.bat` loads the data
  automatically when it is missing.
- **MLflow returns `Invalid Host header`** — the compose file already allows
  the `mlflow:5000` host used inside the Docker network. If you change the
  service name, update `--allowed-hosts`.
- **Spark job is slow on the first run** — the JVM and Iceberg jars are warming
  up; subsequent runs are faster.
- **Docker Desktop struggles** - close other memory-heavy apps, or stop the
  MLflow container: it is the single heaviest one (about 1.4 GB).
- **Superset shows the dashboard but no data** - the Trino connection needs the
  Trino container healthy; check `docker compose ps` and re-seed with
  `docker compose --profile modern run --rm superset-bootstrap`.
- **The seed says the mart tables are not in Postgres yet** - on a fresh stack
  the `churn_marts` DAG has not run, so the seed skips the fourth chart and
  still creates the dashboard. Run
  `docker compose --profile modern exec airflow airflow dags test churn_marts`,
  then run the seed again to add the chart. Both launchers do this order for
  you.

## Files

```
MLflow Exact Stack V2/
├── docker-compose.yml          Vault, MinIO, Nessie, MLflow, Spark+Jupyter + modern profile
├── Dockerfile.spark            Spark 3.5.9 + Iceberg 1.11.0 + Jupyter + MLflow client
├── Dockerfile.mlflow           MLflow 3.17.2 + boto3 for S3 artifacts, plus the assistant patch
├── conf/spark-defaults.conf    Nessie REST catalog + memory settings
├── data/                       the two source batches (deterministic synthetic churn)
├── jobs/
│   ├── make_data.py            regenerate the source batches
│   ├── ingest.py               Spark ingestion, two Nessie commits, time-travel check
│   ├── produce_events.py       synthetic change events for the five owner topics
│   └── kafka_to_iceberg.py     Spark micro-batch: five topics -> five Iceberg tables
├── notebooks/
│   └── lakehouse_mlflow.ipynb  training, MLflow logging, champion alias, chart
├── state/ingest_summary.json   commit hashes + row counts from the last ingestion
├── setup/vault_init.sh         seeds Vault KV, then one policy + AppRole per service
├── setup/vault_fetch.sh        per-service sidecar: AppRole login, renders only its keys
├── setup/minio_provision.sh    one bucket-scoped MinIO user per service, via mc
├── Dockerfile.superset         Superset 4.1.2
├── Dockerfile.airflow          Airflow with the Trino provider
├── Dockerfile.streamlit        Streamlit + Trino client
├── conf/trino/                 catalogs: iceberg (Nessie) + postgresql (federated)
├── conf/superset/              superset_config.py
├── setup/superset_bootstrap.py idempotent databases, datasets, 4 charts, dashboard
├── setup/ui_login.py           launchpad on :8070, one-click logins for Superset, Airflow, MinIO, Vault
├── setup/postgres_init.sql     analytics + superset databases
├── apps/streamlit/app.py       ad-hoc Trino queries in a browser
├── dags/churn_marts.py         hourly Trino -> Postgres marts
├── assets/                     school and tool logos and UI screenshots
│   ├── logos/                  15 stack logos used on the slides (MinIO, Iceberg, Nessie, Spark, Jupyter, MLflow, Trino, Superset, Airflow, Streamlit, Postgres, Vault, Kafka, Debezium, MongoDB)
│   └── screenshots/            ten live screenshots of the running stack (2026-12-22)
├── Dockerfile.producer         producer image
├── start.bat                   the launcher: modern profile + all four UIs
├── reset.bat                   wipe all Docker volumes
├── show_sts.bat                temporary-credential demo against a live stack
├── start.sh              the same launcher for Linux
├── reset.sh               the same full reset for Linux
├── show_sts.sh                 the same temporary-credential demo for Linux
├── START HERE.md               the one-page guide for everyone
├── presentation/
│   ├── MLflow_Exact_Stack_V2_Presentation.pptx   twelve slides: flow, all stacks, recipe, tools, MLflow, Vault, stream, screens, demo, Q&A
│   ├── Presentation_Script.md  speaker notes, demo route, Q&A
│   ├── 1. Introduction to PRISM.pptx             paper intro
│   ├── Lakehouse_Explainer.png one-image visual explainer (current stack)
│   ├── architecture-Microservices and source databases.drawio.png   target drawing, source ownership
│   └── architecture-Production architecture.drawio.png              target drawing, search and warehouse
└── README.md
```

The deck lives in `presentation/` and is one PowerPoint file with twelve slides:
title, the flow explainer, the all-stacks poster, the six-piece recipe, the modern
four tools, MLflow, Vault identity and credential expiry, the optional stream,
the ten live screenshots, both target drawings, the demo route, and Q&A.
The title slide carries the RUPP, FE and DSE logos, and the stack slides use the
tool logos in `assets/logos/`.
`Presentation_Script.md` carries the speech, the live demo route and the prepared
Q&A, and each slide's speaker notes repeat that slide's section of the script.

## Screenshots

### Visual explainer

![Lakehouse Explainer](presentation/Lakehouse_Explainer.png)

