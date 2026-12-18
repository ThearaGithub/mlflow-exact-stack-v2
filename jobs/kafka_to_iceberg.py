"""Kafka to Iceberg: the warehouse branch of the production drawing.

Reads the five owner topics and appends them to five Iceberg tables in the
Nessie catalog. Each micro-batch is one Nessie commit, so every commit hash is
a reproducible version of the event history.

Run inside the Spark container (needs the Kafka connector jar, which --packages
fetches once and caches):

    docker compose --profile stream exec spark spark-submit \
        --master "local[2]" \
        --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.9 \
        /workspace/jobs/kafka_to_iceberg.py
"""

from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    coalesce,
    col,
    concat_ws,
    from_unixtime,
    get_json_object,
    when,
)

BOOTSTRAP = "kafka:9092"
SOURCES = ["sos", "garage", "booking", "billing", "subscription"]
CHECKPOINT = "/workspace/state/checkpoints/kafka_to_iceberg"
TRIGGER = "15 seconds"


def table_for(source: str) -> str:
    return f"nessie.lakehouse.{source}_events"


def create_tables(spark: SparkSession) -> None:
    spark.sql("CREATE NAMESPACE IF NOT EXISTS nessie.lakehouse")
    for source in SOURCES:
        spark.sql(
            f"""
            CREATE TABLE IF NOT EXISTS {table_for(source)} (
                event_id string,
                source string,
                op string,
                record_id string,
                event_ts timestamp,
                payload string
            ) USING iceberg
            """
        )


def write_batch(batch_df, batch_id: int) -> None:
    batch_df.cache()
    rows = batch_df.count()
    print(f"\n=== batch {batch_id}: {rows} events ===", flush=True)
    for source in SOURCES:
        part = batch_df.filter(col("source") == source)
        if part.limit(1).count() == 0:
            continue
        part.writeTo(table_for(source)).append()
        print(f"    {table_for(source)} <- {part.count()} rows", flush=True)
    batch_df.unpersist()


def main() -> None:
    spark = (
        SparkSession.builder.appName("lakehouse-kafka-stream")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")
    create_tables(spark)

    raw = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", BOOTSTRAP)
        .option("subscribe", ",".join(SOURCES))
        .option("startingOffsets", "earliest")
        .load()
    )

    value = col("value").cast("string")
    key = col("key").cast("string")
    after = get_json_object(value, "$.after")
    before = get_json_object(value, "$.before")
    flat_op = get_json_object(value, "$.op")
    flat_ts = get_json_object(value, "$.event_ts")
    ts_ms = get_json_object(value, "$.ts_ms").cast("long")

    event_id = coalesce(
        get_json_object(value, "$.event_id"),
        concat_ws(
            "-",
            col("topic"),
            col("partition").cast("string"),
            col("offset").cast("string"),
        ),
    )
    op = (
        when(flat_op == "c", "I")
        .when(flat_op == "u", "U")
        .when(flat_op == "d", "D")
        .when(flat_op == "r", "I")
        .otherwise(flat_op)
    )
    record_id = coalesce(
        get_json_object(value, "$.record_id"),
        get_json_object(after, "$.record_id"),
        get_json_object(before, "$.record_id"),
        get_json_object(after, "$.id"),
        get_json_object(before, "$.id"),
        get_json_object(after, "$._id"),
        get_json_object(before, "$._id"),
        get_json_object(key, "$.id"),
        get_json_object(key, "$.record_id"),
        get_json_object(key, "$._id"),
    )
    payload = coalesce(
        get_json_object(value, "$.payload"),
        after,
        before,
    )
    event_ts = (
        when(flat_ts.isNotNull(), flat_ts.cast("timestamp"))
        .otherwise(from_unixtime((ts_ms / 1000).cast("long")).cast("timestamp"))
    )

    events = (
        raw.select(
            event_id.alias("event_id"),
            col("topic").alias("source"),
            op.alias("op"),
            record_id.alias("record_id"),
            event_ts.alias("event_ts"),
            payload.alias("payload"),
        )
        .filter(col("op").isNotNull() & col("event_id").isNotNull())
    )

    query = (
        events.writeStream.foreachBatch(write_batch)
        .option("checkpointLocation", CHECKPOINT)
        .trigger(processingTime=TRIGGER)
        .start()
    )
    print(f"streaming from {BOOTSTRAP}; checkpoint {CHECKPOINT}", flush=True)
    query.awaitTermination()


if __name__ == "__main__":
    main()
