"""SQLite storage tools for Xiaoban's personal knowledge graph."""
import argparse
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path
import sqlite3

MIGRATIONS = (1, 2, 3, 4)


@contextmanager
def connect(path, *, readonly=False):
    uri = Path(path).resolve().as_uri() + ("?mode=ro" if readonly else "?mode=rw")
    with closing(sqlite3.connect(uri, uri=True, timeout=10, isolation_level=None)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        yield db


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def migrate(path):
    """Install the graph schema in an existing database, in one transaction."""
    scripts = [Path(__file__).with_name(f"knowledge_schema_v{version}.sql").read_text(encoding="utf-8")
               for version in MIGRATIONS]
    expected = [(version, sha256(script.encode("utf-8")).hexdigest())
                for version, script in zip(MIGRATIONS, scripts)]
    with connect(path) as db, transaction(db):
        db.execute("""CREATE TABLE IF NOT EXISTS kg_schema_history (
            version INTEGER PRIMARY KEY, checksum TEXT NOT NULL
        ) STRICT""")
        history = db.execute("SELECT version, checksum FROM kg_schema_history ORDER BY version").fetchall()
        if history != expected[:len(history)]:
            raise ValueError("Unknown migration history or changed migration SQL")
        # executescript can commit before executing its input. Keep the write lock
        # from the history check through all DDL, including multi-line triggers.
        for entry, schema in zip(expected[len(history):], scripts[len(history):]):
            statement = ""
            for line in schema.splitlines(keepends=True):
                statement += line
                if sqlite3.complete_statement(statement):
                    db.execute(statement)
                    statement = ""
            if statement.strip():
                raise ValueError("Incomplete migration SQL")
            db.execute("INSERT INTO kg_schema_history VALUES (?, ?)", entry)
    return len(history) < len(MIGRATIONS)


def import_mapping(db, version, rows, known_qids):
    """Publish a complete version of approved (qid, kp_id, weight_bp) rows."""
    with transaction(db):
        return publish_mapping(db, version, rows, known_qids)


def publish_mapping(db, version, rows, known_qids):
    """Publish a mapping as part of the caller's catalogue transaction."""
    if not db.in_transaction:
        raise ValueError("Mapping publication requires a transaction")
    rows = sorted(rows)
    if not version.strip() or not rows:
        raise ValueError("A mapping version and at least one row are required")
    totals = {}
    for qid, kp_id, weight in rows:
        if qid not in known_qids or not kp_id or type(weight) is not int or not 1 <= weight <= 10000:
            raise ValueError(f"Invalid mapping for {qid!r}")
        totals[qid] = totals.get(qid, 0) + weight
    if any(total != 10000 for total in totals.values()):
        raise ValueError("Each mapped question must total 10000 basis points")
    if db.execute("SELECT 1 FROM kg_mapping_version WHERE version=?", (version,)).fetchone():
        existing = db.execute("""SELECT qid, kp_id, weight_bp FROM kg_mapping
            WHERE version=? ORDER BY qid, kp_id, weight_bp""", (version,)).fetchall()
        if existing != rows:
            raise ValueError("Published mapping version has different content")
        return False
    db.execute("INSERT INTO kg_mapping_version VALUES (?)", (version,))
    db.executemany("INSERT INTO kg_mapping VALUES (?, ?, ?, ?)",
                   ((version, *row) for row in rows))
    return True


def copy_database(source, destination):
    """Take a consistent SQLite snapshot into a new file. Also used for restore."""
    destination = Path(destination)
    with connect(source, readonly=True) as original:
        destination.touch(exist_ok=False)
        try:
            with closing(sqlite3.connect(destination)) as snapshot:
                original.backup(snapshot)
                if snapshot.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("Snapshot failed integrity_check")
                if snapshot.execute("PRAGMA foreign_key_check").fetchone():
                    raise ValueError("Snapshot failed foreign_key_check")
        except BaseException:
            destination.unlink()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate").add_argument("database", type=Path)
    for command in ("backup", "restore"):
        sub = commands.add_parser(command)
        sub.add_argument("source", type=Path)
        sub.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.command == "migrate":
        print(f"{'Migrated to' if migrate(args.database) else 'Already at'} v{MIGRATIONS[-1]}")
    else:
        copy_database(args.source, args.destination)


if __name__ == "__main__":
    main()
