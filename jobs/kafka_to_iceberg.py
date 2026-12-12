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
from pyspark.sql.functions import col, from_json
from pyspark.sql.types import StringType, StructField, StructType

BOOTSTRAP = "kafka:9092"
SOURCES = ["sos", "garage", "booking", "billing", "subscription"]
CHECKPOINT = "/workspace/state/checkpoints/kafka_to_iceberg"
TRIGGER = "15 seconds"

EVENT_SCHEMA = StructType(
    [
        StructField("event_id", StringType()),
        StructField("source", StringType()),
        StructField("op", StringType()),
        StructField("record_id", StringType()),
        StructField("event_ts", StringType()),
        StructField("payload", StringType()),
    ]
)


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

    events = (
        raw.select(from_json(col("value").cast("string"), EVENT_SCHEMA).alias("json"))
        .filter(col("json.event_id").isNotNull())
        .select(
            "json.event_id",
            "json.source",
            "json.op",
            "json.record_id",
            "json.event_ts",
            "json.payload",
        )
        .withColumn("event_ts", col("event_ts").cast("timestamp"))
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
