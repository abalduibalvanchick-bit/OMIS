"""Доставка тревог и команд учебному шлюзу через RabbitMQ."""
import json
import logging
import os
import time
from uuid import UUID

import pika
import psycopg
from psycopg.types.json import Jsonb
from storage import PostgresStore

QUEUE = "omis.gateway"
DEAD = "omis.undelivered"


def publish_one(store, channel):
    with store.transaction():
        row = store.connection.execute("""
            SELECT id,message_id,kind,priority,payload FROM omis.dispatch_outbox
            WHERE NOT sent ORDER BY priority DESC,id LIMIT 1 FOR UPDATE SKIP LOCKED""").fetchone()
        if row is None:
            return False
        sequence, identifier, kind, priority, payload = row
        body = json.dumps(dict(sequence=sequence, kind=kind, payload=payload)).encode()
        properties = pika.BasicProperties(message_id=str(identifier), priority=priority,
                                          delivery_mode=2, content_type="application/json")
        channel.basic_publish("", QUEUE, body, properties, mandatory=True)
        store.connection.execute("UPDATE omis.dispatch_outbox SET sent=true WHERE id=%s", (sequence,))
    return True


def receive_one(store, channel):
    delivery, properties, body = channel.basic_get(QUEUE, auto_ack=False)
    if delivery is None:
        return False
    try:
        identifier = UUID(properties.message_id or "")
        message = json.loads(body)
        sequence, kind, payload = message["sequence"], message["kind"], message["payload"]
        if type(sequence) is not int or not 0 < sequence < 2**63 or kind not in ("alarm", "command") or not payload["incident"]:
            raise ValueError("Некорректное сообщение")
        if kind == "command":
            device, state = payload["device"], payload["state"]
            if not isinstance(device, str) or not isinstance(state, str):
                raise ValueError("Некорректная команда")
    except (ValueError, KeyError, TypeError, AttributeError):
        channel.basic_nack(delivery.delivery_tag, requeue=False)
        return True
    with store.transaction():
        # Сериализуем повторную обработку той же команды до записи квитанции.
        store.connection.execute("SELECT pg_advisory_xact_lock(%s::bigint)", (sequence,))
        previous = store.connection.execute(
            "SELECT 1 FROM omis.gateway_receipts WHERE message_id=%s", (identifier,)
        ).fetchone()
        if previous is None:
            if kind == "command":
                result = store.connection.execute("""
                    INSERT INTO omis.actuator_state(name,state,last_command) VALUES (%s,%s,%s)
                    ON CONFLICT(name) DO UPDATE SET state=excluded.state,last_command=excluded.last_command
                    WHERE omis.actuator_state.last_command < excluded.last_command
                    RETURNING state""", (device, state, sequence)).fetchone()
                payload = payload | {"applied": result is not None}
            store.connection.execute("""
                INSERT INTO omis.gateway_receipts(message_id,kind,payload) VALUES (%s,%s,%s)
                ON CONFLICT DO NOTHING""", (identifier, kind, Jsonb(payload)))
    channel.basic_ack(delivery.delivery_tag)
    return True


def serve():
    params = pika.ConnectionParameters(host=os.getenv("AMQP_HOST", "127.0.0.1"),
        credentials=pika.PlainCredentials("omis", os.environ["OMIS_BROKER_PASSWORD"]),
        heartbeat=30, blocked_connection_timeout=10)
    db = PostgresStore()
    try:
        with pika.BlockingConnection(params) as connection:
            ch = connection.channel()
            ch.queue_declare(DEAD, durable=True)
            ch.queue_declare(QUEUE, durable=True, arguments={"x-max-priority": 10,
                "x-dead-letter-exchange": "", "x-dead-letter-routing-key": DEAD})
            ch.confirm_delivery()
            while True:
                published = publish_one(db, ch)
                received = receive_one(db, ch)
                if not (published or received):
                    connection.sleep(0.25)
    finally:
        db.close()


if __name__ == "__main__":
    while True:
        try:
            serve()
        except (OSError, psycopg.OperationalError, pika.exceptions.AMQPError) as exc:
            logging.warning("Повтор подключения через 3 с (%s)", type(exc).__name__)
            time.sleep(3)
