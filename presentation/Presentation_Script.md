# MLflow Exact Stack V2 - Presentation Script

This is the readable version of the speaker notes in `MLflow_Exact_Stack_V2_Presentation.pptx`.

The deck is **one slide** that puts every stack and the security story in one picture:
the running data lake, MLflow, the modern BI tools, Vault identity with credential
expiry, and the optional stream path. The two target drawings and ten live screenshots
sit on the same slide.

Use **Presenter View** (`Alt+F5`) during the presentation: the audience sees the one
slide, and you see these notes. This file is for reading, printing, or practising.

## Speaker order

| # | Speaker | Section on the slide | Target time |
|---|---|---|---|
| 1 | Khon Sotheara | Opening + the running stack (DATA, COMPUTE + BI) | 1:30 |
| 2 | Khann Udomvirak | MLFLOW + the modern tools in practice | 1:30 |
| 3 | Chea Sela | IDENTITY + EXPIRY (Vault, AppRole, 20-minute key) | 1:30 |
| 4 | Theng Sivchheng | STREAM + drawings + screenshots + close | 1:30 |

Total: about 6:00, plus the live demo and Q&A. All four stay for Q&A; Theng leads.

## Before you present

- Start the stack with `./start.sh` on Linux or `start.bat` on Windows. Both open the
  launchpad at <http://localhost:8070>.
- The launchpad logs in to Superset, Airflow, MinIO and Vault with one click. Superset
  also signs in as admin directly on <http://localhost:8088> unless
  `SUPERSET_AUTO_LOGIN=0`.
- Open Vault from the launchpad's **Open Vault** button. It lands already signed in.
  The plain `localhost:8200` UI still needs the token `lakehouse-dev-root`.
- If you reset first, click **Run All** once in the notebook so MLflow has the two runs
  and the `v1` champion. Superset seeds four charts on start.
- Put the deck in Presenter View, not Slideshow mode, if you want the notes on your screen.

---

## Slide 1 - ALL STACKS: One lakehouse, every stack, live

*On screen: five lanes on the left (DATA, COMPUTE + BI, MLFLOW, IDENTITY + EXPIRY,
STREAM), the two target drawings top right, a verified-live banner, and a strip of ten
screenshots across the bottom.*

*Time: about 6:00, then the live demo.*

### Opening (Sotheara, 0:20)

> This is the completed picture. We started with the paper's drawing and the MLflow
> question, and we kept building until every box we talk about is a real open-source
> component in one Docker Compose stack. Nothing here is a mock-up. The five lanes on
> the left are what runs; the drawings on the right show how this piece fits the wider
> target design.

### DATA lane (Sotheara, 0:35)

> Start at the top left. Two CSV batches are ingested by a Spark job into MinIO, written
> as Parquet under Apache Iceberg tables, and cataloged by Nessie. The first batch is
> 2,000 rows and the second brings it to 2,500, so there are two Nessie commits. That
> commit history is what lets MLflow point back to an exact data version.
>
> MinIO is the S3 API, so the same code would run against S3 in production. Spark 3.5.9,
> Iceberg 1.11 and Nessie 0.109 are the pinned versions.

### COMPUTE + BI lane (Sotheara, 0:35)

> From the same lake, Trino 484 is the SQL engine. It reads Iceberg through Nessie and
> can join the Postgres marts in one query. Its MinIO key is read-only, so the BI path
> cannot change the lake.
>
> Superset 4.1.2 serves four charts on port 8088: churn by contract, tenure group,
> internet service, and the mart version Airflow writes. Streamlit on 8501 is the
> question box: pick a dimension, get one Trino query and a table. Airflow 2.10.5 runs
> the hourly `churn_marts` DAG: `extract` reads three aggregates from Trino, `load`
> writes them to Postgres. On this run the marts hold 3, 4 and 3 rows.
>
> The line to land: same table, four doors. Trino queries it, Superset and Streamlit
> show it, Airflow turns it into Postgres marts. There is no Dremio and no Tableau in
> this path.

### MLFLOW lane (Udomvirak, 0:45)

> This is the lane that answers the original MLflow question. Spark reads the same
> Iceberg table through Nessie and trains two models, `rf-100` and `rf-300`. JupyterLab
> runs the notebook and keeps the outputs. MLflow 3.17.2 logs each run's parameters,
> metrics, artifacts and the exact Nessie commit used for training: `rf-100` scores
> ROC AUC 0.799 and `rf-300` scores 0.785.
>
> The better run becomes version 1 of `churn_classifier`, and the `champion` alias
> points at it. A serving job loads `models:/churn_classifier@champion`. That is why
> the commit is the bridge: the dashboard and the model read the same lake version, and
> MLflow records which version each model learned from.

### MLFLOW lane, modern tools in practice (Udomvirak, 0:45)

> In practice, four tools carry the modern front end. Trino is the SQL layer. Superset
> is the dashboard, seeded automatically with the connection, dataset, four charts and
> dashboard. Airflow is the schedule, one DAG every hour into Postgres. Streamlit is
> the ad-hoc question box.
>
> Proof points if asked: 2,500 rows from Trino, four charts in Superset, three marts of
> 3, 4 and 3 rows from the DAG, and two runs in MLflow. The honest limit: these four are
> a second front end. Model tracking stays in MLflow.

### IDENTITY + EXPIRY lane (Sela, 1:30)

> This lane merges the Vault and STS story into one line. There are two separate
> questions: who is the service, and how long may its credential act.
>
> Vault 2.2.2 answers the first. `vault-init` writes one policy and one AppRole for each
> of Nessie, MLflow and Trino. Each sidecar logs in with its own `role_id` and
> `secret_id`, gets a one-hour token with a read-only policy, and renders only its own
> path under `secret/lakehouse/s3/<service>`. A denied read aborts the sidecar instead
> of writing an empty key. The root token stays in `vault-init`, which exits before any
> consumer starts.
>
> MinIO enforces the second half. `nessie-svc` writes `warehouse`, `mlflow-svc` writes
> `mlflow`, and `trino-svc` reads `warehouse` only. A foreign bucket or a write returns
> access denied, so each identity is refused outside its own scope.
>
> Then there is lifetime. `show_sts.sh` exchanges the Nessie identity for a MinIO service
> account with a 20-minute expiry. The temporary key lists `warehouse`, is refused on
> `mlflow`, and is then revoked. It is not AWS STS: it is a MinIO service account
> issued with `mc admin user svcacct add --expiry`, and its rights cannot exceed its
> parent. Same shape, short-lived, scoped and revocable; MinIO is the mechanism.
>
> Be honest about the limits: Vault is dev mode and in memory, nothing rotates
> automatically, MinIO refuses an expiry under 15 minutes, the MinIO root pair remains
> as one bootstrap secret, and everything is plain HTTP on localhost. Production adds
> renewal, scheduled rotation, revocation on demand and TLS.

### STREAM lane and the drawings (Sivchheng, 0:35)

> The bottom lane is optional and separate: Debezium through Kafka Connect, one Kafka
> broker in KRaft mode with five owner topics, a Spark micro-batch that writes each
> topic to its own Iceberg table with one Nessie commit per batch, and Trino can read
> those tables. It needs `--profile stream` and is not part of the normal demo.
>
> The two drawings at the top right are the target architecture. The left one is
> microservices and source databases; the right one is production, including search
> and monitoring. Built here is the data-warehouse band, the modern BI tools, MLflow,
> Vault identity and the optional stream. Elasticsearch, the Spring Boot services,
> Traefik, RabbitMQ, K3s, Prometheus, cAdvisor, Grafana and five live source databases
> are target design only. Never claim they are running.

### Screenshots and proof (Sivchheng, 0:25)

> Along the bottom are ten screenshots from the running stack: the launchpad, Superset's
> four-chart dashboard, the Airflow DAG, Streamlit, the two MLflow runs, JupyterLab, the
> MinIO warehouse, the Vault dashboard, the Trino UI and the Nessie REST API. The banner
> carries the numbers we can show live: 2,500 rows, two commits, two runs, four charts,
> 3/4/3 marts, three AppRoles, and a 20-minute key that was revoked.
>
> The launchpad on 8070 signs in to Superset, Airflow, MinIO and Vault, so the demo has
> no password typing. Read the full-screen repo README for the same screenshots at full
> size and both target drawings at full resolution.

### Close (Sivchheng, 0:15)

> Vault answers who the service is; MinIO answers how long it may act; MLflow makes
> every model traceable to its data. One stack, every box live, and no password in a
> file. Thank you. Questions?

---

## Live demo route (about 4 minutes, four stops)

Use this after the slide, or if someone asks to see it.

1. **Launchpad, <http://localhost:8070>.** One page for every UI. Click Superset first:
   it opens as `Lakehouse Admin`; the auto-login is in `conf/superset/superset_config.py`
   and can be disabled with `SUPERSET_AUTO_LOGIN=0`.
2. **Superset dashboard.** Show the four charts on port 8088. Open the SQL Lab or Trino
   for the federated query:
   `SELECT * FROM postgresql.public.mart_churn_by_contract;`
   That is Trino reading the Airflow-written Postgres marts in the same session as the
   lake.
3. **MLflow and JupyterLab.** Experiment `churn-lakehouse-exact-stack`, open a run:
   Parameters shows `training_nessie_commit`; Metrics compares ROC AUC; Models shows
   `churn_classifier` with the `champion` alias. If the stack was reset, run the notebook
   with **Run All** once. If it was preserved, do not run it again; just show the saved
   runs and outputs.
4. **Vault and the temporary credential.** Open Vault from the launchpad's **Open Vault**
   button, which lands signed in through `/login/vault`. Auth Methods lists one AppRole
   per service; each policy reads one secret path. Run `./show_sts.sh` (or
   `show_sts.bat`): it issues a 20-minute MinIO service account, lists `warehouse`,
   gets denied on `mlflow`, and revokes it.

The first build takes several minutes; later runs are cached. On an 8 GB laptop, avoid
running the full stream profile next to the modern profile and MLflow. To change the
temporary key lifetime, pass `TTL="30 minutes"` to the Compose action; MinIO rejects
anything under 15 minutes.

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
