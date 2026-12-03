"""Перенос прежней базы или восстановление копии в пустую схему PostgreSQL."""
import argparse
import gzip
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from psycopg import sql
from storage import COLLECTIONS, PostgresStore, table


def read_source(path):
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as file:
            snapshot = json.load(file)
        if set(snapshot) != set(COLLECTIONS):
            raise ValueError("Неполная копия.")
        for name, records in snapshot.items():
            for key, value in records:
                yield name, key, value
    else:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as old:
            for name, key, raw in old.execute("SELECT collection,key,payload FROM records ORDER BY rowid"):
                yield name, key, json.loads(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    path = parser.parse_args().source
    store = PostgresStore()
    try:
        with store.transaction():
            for name in COLLECTIONS:
                if store.connection.execute(sql.SQL("SELECT 1 FROM {} LIMIT 1").format(table(name))).fetchone():
                    raise ValueError("Для импорта нужна пустая база. Исходные данные сохранены.")
            for name, key, value in read_source(path):
                store.put(name, key, value)
    finally:
        store.close()


if __name__ == "__main__":
    main()
