# MLflow Exact Stack V2 - Presentation Script

This is the readable version of the speaker notes in `MLflow_Exact_Stack_V2_Presentation.pptx`.
The deck is **one PowerPoint file with twelve slides**. Each section below matches the speaker notes on that slide, in order.
Use **Presenter View** (`Alt+F5`) during the presentation: the audience sees the slide, and you see these notes.

## Speaker order

| Slide | Section | Speaker | Target time |
|---|---|---|---|
| 1 | Title: The lakehouse, completed | Sotheara | 0:30 |
| 2 | 01 - THE FLOW: How the lakehouse flows | Sotheara | 1:00 |
| 3 | 02 - ALL STACKS: One lakehouse, every stack, live | Sotheara | 0:50 |
| 4 | 03 - THE RECIPE: Six pieces, assembled bottom-up | Sotheara | 0:40 |
| 5 | 04 - THE NEW FOUR: Same table, four doors | Udomvirak | 0:45 |
| 6 | 05 - THE MLFLOW LAYER: From data version to model version | Udomvirak | 0:45 |
| 7 | 06 - IDENTITY + EXPIRY: Who a service is, and how long its key may act | Sela | 1:10 |
| 8 | 07 - THE STREAM (OPTIONAL): The change-stream path | Sivchheng | 0:35 |
| 9 | 08 - SCREENS: Ten UIs, one running stack | Sivchheng | 0:25 |
| 10 | 09 - TARGET VS BUILT: What the drawings show, and what runs here | Sivchheng | 0:30 |
| 11 | 10 - LIVE DEMO: Four minutes, four stops | All four | 0:35 |
| 12 | 11 - Q&A + CLOSE: Questions we expect | All four | 0:35 |

Total: about 8:00, plus the live demo and Q&A. All four stay for Q&A; Sivchheng leads.

## Before you present

- Start the stack with `./start.sh` on Linux or `start.bat` on Windows. Both open the launchpad at <http://localhost:8070>.
- The launchpad logs in to Superset, Airflow, MinIO and Vault with one click. Superset also signs in as admin directly on <http://localhost:8088> unless `SUPERSET_AUTO_LOGIN=0`.
- Open Vault from the launchpad's **Open Vault** button. It lands already signed in. The plain `localhost:8200` UI still needs the token `lakehouse-dev-root`.
- If you reset first, click **Run All** once in the notebook so MLflow has the two runs and the `v1` champion. Superset seeds four charts on start.
- Put the deck in Presenter View, not Slideshow mode, if you want the notes on your screen.
- Both drawio drawings are target design. The search side and monitoring stack are not running.

---

## Slide 1 - Title: The lakehouse, completed

*Speaker: Sotheara  ·  Target time: 0:30*

Open with the question: where does MLflow fit, and how would you build every box in the drawing. This deck is one file, twelve slides. It covers the flow, the running stack, the recipe, the modern four tools, the MLflow bridge, Vault identity and credential expiry, the optional stream, the live screenshots, the target drawings, the demo route, and Q&A. Everything shown is a real open-source component running in Docker on this laptop, not a mock-up.

Speaker order: Sotheara opens and covers the data and BI lanes; Udomvirak covers the modern four and MLflow; Sela covers identity and expiry; Sivchheng covers the stream, drawings and close. All four stay for Q&A.

---

## Slide 2 - 01 - THE FLOW: How the lakehouse flows

*Speaker: Sotheara  ·  Target time: 1:00*

This is the one-page flow, and the quickest way to explain the whole system. Start at the left: two CSV batches are ingested by Spark into MinIO as Parquet under Apache Iceberg, with Nessie cataloging every commit. The first batch is 2,000 rows and the second brings it to 2,500.

From that one versioned table, two paths read the same data. On the BI path, Trino 484 is the SQL engine, Superset 4.1.2 shows four charts, Streamlit 8501 answers ad-hoc questions, and Airflow 2.10.5 writes the hourly Postgres marts, 3 / 4 / 3 rows. On the ML path, Spark trains rf-100 and rf-300, JupyterLab runs the notebook, and MLflow 3.17.2 records the exact Nessie commit, metrics and the champion alias.

Land the big idea: MinIO stores files, Iceberg makes them tables, Nessie versions them, Spark and Trino read them, and MLflow versions the models. Vault sits beside the stack: one AppRole, one read-only secret path and one bucket-scoped MinIO key per service. There is no Dremio and no Tableau in this path.

---

## Slide 3 - 02 - ALL STACKS: One lakehouse, every stack, live

*Speaker: Sotheara  ·  Target time: 0:50*

This is the full running stack on one slide: sixteen open-source tools, twenty-one Compose services across both profiles, all live. Read the five lanes from top to bottom.

DATA: two CSV batches, the Spark 3.5.9 job, then MinIO, Iceberg 1.11 and Nessie 0.109 with two commits. COMPUTE + BI: Trino 484 read-only, Superset 4.1.2 with four charts, Streamlit 8501, Airflow 2.10.5 and the Postgres marts at 3 / 4 / 3 rows. MLFLOW: Spark ML training rf-100 and rf-300, JupyterLab, MLflow 3.17.2 tracking and the churn_classifier registry with v1 and the champion alias. IDENTITY + EXPIRY: Vault 2.2.2 AppRoles, one service equals one read-only secret path, one bucket-scoped MinIO user per service, and the 20-minute temporary key that is revoked. STREAM: Debezium through Kafka Connect, Kafka 3.9 with five owner topics, Spark micro-batch, one Iceberg table per owner.

The two target drawings at top right are the wider design. The banner carries the numbers verified live: 2,500 rows, two commits, two runs, four charts, 3/4/3 marts, three AppRoles, and a 20-minute key that was revoked. The screenshot strip shows every UI from the running stack.

---

## Slide 4 - 03 - THE RECIPE: Six pieces, assembled bottom-up

*Speaker: Sotheara  ·  Target time: 0:40*

Six pieces, assembled bottom-up. You do not buy a lakehouse; you assemble it from open components. Name the role and the pinned version of each card.

Storage is MinIO, the S3-compatible object storage. Table format is Apache Iceberg 1.11: ACID tables on plain Parquet with snapshots. Catalog is Project Nessie 0.109: Git-style commits and branches for the whole warehouse. Ingestion is Spark 3.5.9: the two CSV batches land as two commits, 2,000 then 2,500 rows. Compute is Spark for ML and Trino 484 for BI, two engines on the same table. ML lifecycle is MLflow 3.17.2: run tracking, model registry, champion alias, artifacts in MinIO.

The seventh piece is not in his drawing: Vault 2.2.2. It stores no data, only credentials. Each service gets its own AppRole, its own read-only secret path and its own bucket-scoped MinIO key. The root token lives only in vault-init, which exits before any consumer starts. In production, MinIO becomes S3 and local Spark becomes managed Spark without changing the notebook.

---

## Slide 5 - 04 - THE NEW FOUR: Same table, four doors

*Speaker: Udomvirak  ·  Target time: 0:45*

Same table, four doors. These four tools are open source, they read the same Iceberg table, and there is no Dremio and no Tableau in the path. Take the four cards left to right.

Trino 484 on 8080 is the SQL engine. It reads Iceberg through Nessie, joins the Postgres marts in the same query, and its MinIO key is read-only so the BI path cannot alter the lake. Superset 4.1.2 on 8088 is the dashboard: four charts for churn by contract, tenure group, internet service and the mart version, seeded automatically by a bootstrap script; on localhost it signs in as admin by default. Airflow 2.10.5 on 8085 runs the hourly churn_marts DAG: extract reads three aggregates from Trino, load writes 3 / 4 / 3 rows into Postgres, and each load clears its table first so a rerun does not double count. Streamlit on 8501 is the question box: pick a dimension, get one Trino query, totals and a table.

The line to land: Trino queries it, Superset and Streamlit show it, Airflow turns it into Postgres marts. All of it reads the commit Spark wrote, so the dashboard and the model cannot disagree. Proof if asked: 2,500 rows from Trino, four charts, 3/4/3 marts. Honest limit: these four are the front end; model tracking stays in MLflow.

---

## Slide 6 - 05 - THE MLFLOW LAYER: From data version to model version

*Speaker: Udomvirak  ·  Target time: 0:45*

This is the slide that answers where MLflow fits. The lakehouse side has two Nessie commits: a training commit with 2,000 rows and main with 2,500 rows. The table name can carry a commit hash, so Spark trains on the exact historical version. The slide shows placeholder hash slots because a fresh ingest issues new hashes; read the live values from the notebook or MLflow.

Each run logs training_nessie_commit, the row count and the metrics. rf-100 scores ROC AUC 0.799 and rf-300 scores 0.785. The better run becomes version 1 of churn_classifier and the champion alias points at it; a serving job loads models:/churn_classifier@champion. Why a commit and not a snapshot id: Nessie exposes only the snapshot belonging to the current commit, so the commit hash is the Git-like handle, and the same hash is logged in MLflow. Verified live: two runs, one model, two versions, one alias.

---

## Slide 7 - 06 - IDENTITY + EXPIRY: Who a service is, and how long its key may act

*Speaker: Sela  ·  Target time: 1:10*

Two separate questions: who is the service, and how long may its credential act. Vault answers the first. vault-init writes one policy and one AppRole each for Nessie, MLflow and Trino, then exits. Each sidecar logs in with its own role_id and secret_id, gets a one-hour token with a read-only policy, and renders only its own path under secret/lakehouse/s3. A denied read aborts the sidecar instead of writing an empty key. The root token never leaves vault-init.

MinIO enforces the second half. nessie-svc writes warehouse, mlflow-svc writes mlflow, trino-svc reads warehouse only, and each key is refused outside its bucket. show_sts.sh exchanges the Nessie identity for a MinIO service account with a 20-minute expiry. The temporary key lists warehouse, is refused on mlflow, and is then revoked. It is not AWS STS; it is a MinIO service account issued with mc admin user svcacct add --expiry, and its rights cannot exceed its parent.

Be honest about the limits: Vault is dev mode and in memory, nothing rotates automatically, MinIO rejects an expiry under 15 minutes, the MinIO root pair remains one bootstrap secret, and everything is plain HTTP on localhost. Production adds renewal, rotation, revocation and mTLS. Verified live: three AppRoles, three MinIO users, three secret paths, and a 20-minute key issued, scoped, denied and revoked.

---

## Slide 8 - 07 - THE STREAM (OPTIONAL): The change-stream path

*Speaker: Sivchheng  ·  Target time: 0:35*

The bottom lane is optional and separate. In the target drawing, five owner services send changes: SOS and Garage CMS from PostgreSQL through WAL or logical replication, and Booking, Billing and Subscription from MongoDB through change streams. Debezium through Kafka Connect captures those changes into five Kafka topics: sos, garage, booking, billing and subscription. A Spark micro-batch writes each topic to its own Iceberg table, one commit per batch, and Trino can read them. It needs --profile stream and is not part of the normal demo.

In this repo the producer is synthetic: jobs/produce_events.py plays the five owners, and kafka_to_iceberg.py writes the five event tables. Debezium itself was tested with temporary PostgreSQL, MySQL and MongoDB containers, one table each, not the five real production databases.

The target drawings add more than this lane: Elasticsearch and the Spring Boot search API and indexer, Traefik, RabbitMQ, K3s, Prometheus, cAdvisor, Grafana, and five live source databases. Those are target design only. Never claim the search side or the monitoring stack is running.

---

## Slide 9 - 08 - SCREENS: Ten UIs, one running stack

*Speaker: Sivchheng  ·  Target time: 0:25*

These are ten real screenshots from the modern profile, taken on 2026-12-22. Top row: the launchpad on 8070, Superset with four charts, the churn_marts Airflow DAG, Streamlit, and MLflow with two runs. Bottom row: JupyterLab with the notebook, MinIO with the warehouse bucket, the Vault dashboard, the Trino 484 UI, and the Nessie REST API.

The launchpad signs in to Superset, Airflow, MinIO and Vault with one click, so the live demo has no password typing. Superset also auto-signs in on 8088 unless SUPERSET_AUTO_LOGIN=0. Full-size copies and the same screenshots are in README.md and assets/screenshots/.

---

## Slide 10 - 09 - TARGET VS BUILT: What the drawings show, and what runs here

*Speaker: Sivchheng  ·  Target time: 0:30*

These are the two drawings that define the target. The left one is microservices and source databases: five owner domains, PostgreSQL and MongoDB, Kafka and RabbitMQ, the search path and the data-warehouse path. The right one is the production architecture: it adds K3s, Traefik, Elasticsearch, Spring Boot services, and Prometheus with cAdvisor and Grafana.

This repo builds the data-warehouse band of the right drawing: Debezium through Kafka Connect, Kafka, Spark, Iceberg, MinIO, Trino, plus Superset, Streamlit, Airflow, Postgres marts, MLflow, Vault identity and the optional stream. The search side and monitoring stack are not built. Five live source databases are not connected: the stream profile uses a synthetic producer shaped like them. Say that plainly before anyone asks.

---

## Slide 11 - 10 - LIVE DEMO: Four minutes, four stops

*Speaker: All four  ·  Target time: 0:35*

Live demo route, about four minutes after the deck. Start with ./start.sh on Linux or start.bat on Windows; both open the launchpad on 8070.

Stop one: the launchpad. Click Superset first and it opens as Lakehouse Admin; the Open Vault button lands signed in. Stop two: Superset on 8088. Show the four charts, then run the federated query SELECT * FROM postgresql.public.mart_churn_by_contract in Trino to show 3 rows from the Airflow-written marts. Stop three: MLflow on 5000 and JupyterLab on 8888. Experiment churn-lakehouse-exact-stack, open a run, show training_nessie_commit in Parameters, compare ROC AUC in Metrics, then Models with churn_classifier and the champion alias. Run All in the notebook only if the stack was reset; if it was preserved, do not run it again. Stop four: Vault from the launchpad, show the three AppRoles, then run ./show_sts.sh or show_sts.bat: 20-minute service account, lists warehouse, AccessDenied on mlflow, revoked.

First build takes several minutes; later runs are cached. On an 8 GB laptop do not run the full stream profile next to the modern profile and MLflow. To change the lifetime pass TTL='30 minutes'; MinIO rejects anything under 15 minutes.

---

## Slide 12 - 11 - Q&A + CLOSE: Questions we expect

*Speaker: All four  ·  Target time: 0:35*

Close with the questions we expect. What is actually running: MinIO, Iceberg, Nessie, Spark, JupyterLab, MLflow, Trino, Superset, Airflow, Streamlit, Postgres, Vault, the launchpad, and optionally Kafka, Kafka Connect and the producer. Not running: Elasticsearch, the Spring Boot search API and indexer, Traefik, RabbitMQ, K3s, Prometheus, cAdvisor, Grafana, and five live source databases.

Why a Nessie commit: it is the Git-like handle that survives branches, and MLflow logs the same hash as training_nessie_commit. Is this AWS STS: no, it is a MinIO service account with --expiry and inherited permissions. What changes in production: managed services replace the local ones, Vault becomes persistent, and rotation, revocation and mTLS are added.

Finish with the one sentence: Vault answers who the service is; MinIO answers how long it may act; MLflow makes every model traceable to its data. Thank you. Questions?

---

## Q&A: short answers

Keep these to two sentences. If the question needs more, it is a follow-up conversation.

**"What is actually running versus target design?"**
Running: MinIO, Iceberg, Nessie, Spark, JupyterLab, MLflow, Trino, Superset, Airflow,
Streamlit, Postgres, Vault, the launchpad, and the optional Kafka, Kafka Connect and
producer in the stream profile. Not running: Elasticsearch, the Spring Boot search API
and indexer, Traefik, RabbitMQ, K3s, Prometheus, cAdvisor, Grafana, and five live source
databases. They are drawn as the wider target only.

**"Why a Nessie commit instead of an Iceberg snapshot id?"**
Nessie exposes only the snapshot that belongs to the current commit, so the commit hash
is the Git-like handle and survives branches. The same hash is logged in MLflow as
`training_nessie_commit`, which makes the model reproducible from data to registry.

**"What would change in production?"**
Managed services replace the local ones one by one: MinIO becomes S3, local Spark becomes
managed Spark, and the notebook code does not change. The identity layer is already per
service; production adds scheduled rotation, revocation, real Vault storage and mTLS.

**"Is this AWS STS?"**
No. It is a MinIO service account created with `mc admin user svcacct add --expiry`, and
its permissions are inherited from the parent user. Same idea as STS, short-lived, scoped
and revocable, but the mechanism is MinIO's, not `AssumeRole`.

**"Why 20 minutes and not 15?"**
MinIO refuses any expiry under 15 minutes and rounds down, so an exact 15 can be rejected
once a second has passed. Twenty leaves a margin and still fits in a demo.

**"What stops the temporary key from reading the other bucket?"**
The same policy the parent user already had. A service account cannot exceed its parent,
so the temp key reaches `warehouse` and nothing else; `mlflow` returns AccessDenied.

**"What happens when the 20 minutes run out?"**
MinIO stops accepting the key. The demo also revokes it explicitly, so nothing is left
behind either way.

**"Why have Vault at all if MinIO enforces the bucket?"**
They enforce different things. Vault decides who may read which secret and gives each
service a lease; MinIO decides which bucket that identity may touch. Two independent
enforcement points is the point.

**"Is the root account still around?"**
Yes, and we say so. MinIO's root pair comes from `.env` because the server needs it to
start; it is used to issue and revoke the temporary credential, and no application reads
it. Vault's root token exists only in `vault-init`, which exits before consumers start.

**"If he asks about Vault, where do I click?"**
Open <http://localhost:8070/login/vault> or use the launchpad button; it lands signed in
as root through the launchpad origin. Auth Methods -> approle lists one role per service:
`lakehouse-s3-nessie`, `lakehouse-s3-mlflow` and `lakehouse-s3-trino`. In MinIO's console
the users are `nessie-svc` (rw on `warehouse`), `mlflow-svc` (rw on `mlflow`) and
`trino-svc` (ro on `warehouse`).

**"Why did the dashboard change from the old demo?"**
The old path used Dremio and Tableau. This version uses Trino as the SQL engine and
Superset for the dashboard, plus Streamlit for ad-hoc questions and Airflow for the
hourly Postgres marts. Superset is seeded by a script, so there is no workbook to open.

**"Does the lakehouse demo still work the same?"**
Yes. Same 2,500 rows, same Nessie `main`, same dashboard and model. The credential path
changed, and the modern front end is new; the data path did not.

**"What are you actually building?"**
A versioned storage system. The churn data is only the test load: it lets us prove that
the same table can serve a dashboard and train a model, and that MLflow can trace the
model back to the exact data version.

**"Is the data real?"**
No, it is deterministic synthetic data. The point is the system and the traceability, not
churn-prediction accuracy.

**"Where is the code?"**
`github.com/ThearaGithub/mlflow-exact-stack-v2` on `main`. The deck and this script are
in `presentation/`, the live screenshots are in `assets/screenshots/`, and the temporary
credential demo is `show_sts.sh` plus `setup/temp_creds_demo.sh`.

---

## If you reset first

`reset.sh` / `reset.bat` wipes every Docker volume, including MLflow's database and the
notebook outputs. Start again with `./start.sh` or `start.bat`. On a fresh machine or
after a reset, MLflow is empty: open
<http://localhost:8888/lab/tree/notebooks/lakehouse_mlflow.ipynb> and click **Run All**
once. That creates `rf-100` and `rf-300` and makes v1 the `champion` alias. If you click
**Run All** again, it adds versions and moves the champion.

## One-line close

> MLflow does not replace the lakehouse. It makes every model traceable to its data.
