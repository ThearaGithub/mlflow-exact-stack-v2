"""Simulate the five owning microservices as change events on Kafka.

One topic per owner, exactly like the production drawing:

    sos, garage, booking, billing, subscription

Every event carries what changed (`op` I/U/D), which record (`record_id`), and
the record itself as JSON. The data is synthetic; the shape is the real one.

Run inside the stack:
    docker compose --profile stream up -d --build search-producer
    docker compose logs -f search-producer
"""

import json
import os
import time
import uuid
from datetime import datetime, timezone

from kafka import KafkaProducer
from kafka.admin import KafkaAdminClient, NewTopic

BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092")
INTERVAL = float(os.environ.get("EVENT_INTERVAL", "2"))
SOURCES = ["sos", "garage", "booking", "billing", "subscription"]


def ensure_topics() -> None:
    admin = KafkaAdminClient(bootstrap_servers=BOOTSTRAP, client_id="topic-boot")
    existing = set(admin.list_topics())
    missing = [NewTopic(name=s, num_partitions=1, replication_factor=1)
               for s in SOURCES if s not in existing]
    if missing:
        admin.create_topics(missing)
        print(f"created topics: {[t.name for t in missing]}", flush=True)
    admin.close()


def sos_record(n: int) -> dict:
    return {
        "record_id": f"sos-{n % 40:03d}",
        "case_no": f"SOS-2026-{n % 40:04d}",
        "vehicle": f"Toyota Camry {2018 + n % 6}",
        "status": ["open", "in_repair", "closed"][n % 3],
        "garage_id": f"g-{n % 7:02d}",
    }


def garage_record(n: int) -> dict:
    return {
        "record_id": f"g-{n % 40:03d}",
        "name": f"Garage {n % 40:03d}",
        "city": ["Phnom Penh", "Siem Reap", "Battambang"][n % 3],
        "services": ["oil", "brake", "ac", "body"][: 1 + n % 4],
        "rating": round(3.5 + (n % 15) / 10, 1),
    }


def booking_record(n: int) -> dict:
    return {
        "record_id": f"b-{n % 60:03d}",
        "garage_id": f"g-{n % 7:02d}",
        "customer_id": f"c-{n % 25:03d}",
        "status": ["requested", "confirmed", "done", "cancelled"][n % 4],
        "slot": f"2026-12-{1 + n % 28:02d}T{9 + n % 8:02d}:00",
    }


def billing_record(n: int) -> dict:
    return {
        "record_id": f"inv-{n % 50:03d}",
        "booking_id": f"b-{n % 60:03d}",
        "amount_usd": round(25 + (n % 40) * 3.5, 2),
        "status": ["issued", "paid", "void"][n % 3],
    }


def subscription_record(n: int) -> dict:
    return {
        "record_id": f"sub-{n % 30:03d}",
        "plan": ["basic", "plus", "premium"][n % 3],
        "status": ["active", "past_due", "cancelled"][n % 5 == 0 and 2 or 0],
        "renewal": f"2027-0{1 + n % 9}-15",
    }


BUILDERS = {
    "sos": sos_record,
    "garage": garage_record,
    "booking": booking_record,
    "billing": billing_record,
    "subscription": subscription_record,
}


def main() -> None:
    ensure_topics()
    producer = KafkaProducer(
        bootstrap_servers=BOOTSTRAP,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        linger_ms=50,
    )
    print(f"producing to {BOOTSTRAP} every {INTERVAL}s: {', '.join(SOURCES)}", flush=True)

    n = 0
    while True:
        source = SOURCES[n % len(SOURCES)]
        record = BUILDERS[source](n)
        op = "I" if n < len(SOURCES) * 2 else ("U" if n % 5 else "D")
        event = {
            "event_id": str(uuid.uuid4()),
            "source": source,
            "op": op,
            "record_id": record["record_id"],
            "event_ts": datetime.now(timezone.utc).isoformat(),
            "payload": record,
        }
        producer.send(source, event)
        producer.flush()
        print(f"{source:12s} {op} {record['record_id']}", flush=True)
        n += 1
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
