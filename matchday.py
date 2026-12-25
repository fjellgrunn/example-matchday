"""A single-writer match desk. Runs entirely on the synthetic Cup fixture."""

from __future__ import annotations

import argparse
import json
import os
import re
from collections.abc import Iterator, Sequence
from contextlib import contextmanager, suppress
from datetime import datetime, timedelta
from pathlib import Path
from typing import Protocol
from uuid import uuid4

import duckdb
import fjell_schema as schema
from fjell_core import Conflict
from fjell_lib import MemoryStore
from fjell_lib_duckdb import DuckArchive, Edition
from fjell_lib_mongodb import MongoStore
from fjell_lib_redis import RedisStore
from fjell_store_codec import StoreCodec
from fjell_types import Item, Key, loads
from pymongo import MongoClient
from redis import Redis
from redis.exceptions import RedisError

ROOT = Path(__file__).parent
MODEL = schema.domain(json.loads((ROOT / "fixtures/cup.json").read_text()))
MATCH = Key("match", "m42")
CODEC = StoreCodec(MODEL, "cup")
INITIAL = tuple(CODEC.snapshot(loads((ROOT / "fixtures/cup-items.json").read_text())))
AT_WHISTLE = {row.key: row for row in INITIAL}
APPEARANCES = tuple(row.key for row in INITIAL if row.key.kt == "appearance")
TEAMS = ("harbor", "summit")
MAX_GOALS = 30


class Desk(Protocol):
    def get(self, key: Key) -> Item | None: ...
    def replace(self, expected: Item, replacement: Item) -> None: ...


def required(desk: Desk | Edition, key: Key) -> Item:
    row = desk.get(key)
    if row is None or row.key != key:
        raise ValueError("Missing or mismatched Item")
    return row


def revise(desk: Desk, before: Item, after: Item, *, official: bool) -> None:
    """Only the official can change a goal count. Write against the observed row."""
    if not official or before.key not in APPEARANCES or before.key.parent() != MATCH:
        raise PermissionError
    goals = after.to_dict().get("goals")
    if type(goals) is not int or not 0 <= goals <= MAX_GOALS:
        raise ValueError("Goals must be a whole number between 0 and 30")
    if before.with_fields(goals=goals) != after:
        raise ValueError("Only goals may change")
    if before == after:
        raise ValueError("No change")
    row = after.to_dict()
    # A deterministic practice clock. Advance the record even if a later edit
    # restores the original score so an old compare-and-set still fails.
    event = row["events"]["updated"]
    stamp = datetime.fromisoformat(event["at"]) + timedelta(milliseconds=1)
    event["at"] = stamp.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    desk.replace(before, Item(schema.item(MODEL, row)))


def lineup() -> list[dict]:
    """Only the public directory and approved match links leave the server."""
    people = []
    for key in APPEARANCES:
        a = AT_WHISTLE[key]
        reg = AT_WHISTLE[a.reference("registration")]
        player = AT_WHISTLE[reg.reference("player")]
        team = reg.key.parent().parent()
        people.append(
            {
                "id": key.pk,
                "registration": reg.key.to_dict(),
                "team": team.pk,
                "player": schema.project(MODEL, player.to_dict(), "directory"),
                "shirt": a.to_dict()["shirt"],
                "goals": a.to_dict()["goals"],
            }
        )
    return people


def verify_scope(row: Item) -> None:
    baseline = AT_WHISTLE[row.key].to_dict()
    raw = row.to_dict()
    if row.key in APPEARANCES:
        goals = raw["goals"]
        if type(goals) is not int or not 0 <= goals <= MAX_GOALS:
            raise ValueError("Invalid match total")
        baseline["goals"] = goals
        baseline["events"]["updated"]["at"] = raw["events"]["updated"]["at"]
    if raw != baseline:
        raise ValueError("Match identity or public lineup changed")


def from_edition(edition: Edition, key: Key, cache: RedisStore | None) -> tuple[Item, bool]:
    """Cache only a private, immutable edition. A connection failure is a miss."""
    if cache is not None:
        try:
            cached = cache.get(key)
            if cached is not None:
                return cached, True
        except RedisError:
            return required(edition, key), False
    value = required(edition, key)
    if cache is not None:
        # A failed best-effort copy never changes the authoritative score.
        with suppress(RedisError):
            cache.create(value)
    return value, False


def build_report(desk: Desk, client: Redis | None = None) -> tuple[dict, int]:
    """Freeze the 27 known identities under a single writer, then project six."""
    current = [required(desk, key) for key in AT_WHISTLE]
    for row in current:
        verify_scope(row)
    report: dict = {"format": "fjell.matchday/1"}
    hits = 0
    with duckdb.connect(":memory:", config={"threads": 1}) as db:
        archive = DuckArchive(db, CODEC)
        archive.initialize()
        for name, rows in (("whistle", INITIAL), ("review", current)):
            archive.capture(name, rows)
            edition = archive.at(name)
            if edition.verify() != len(INITIAL):
                raise ValueError("Incomplete edition")
            # A new namespace per capture prevents short-lived report keys
            # from leaking across editions, operators or parallel test runs.
            cache = (
                None
                if client is None
                else RedisStore(client, StoreCodec(MODEL, uuid4().hex), ttl_ms=60_000)
            )
            public = []
            for key in APPEARANCES:
                first, _ = from_edition(edition, key, cache)
                repeat, hit = from_edition(edition, key, cache)
                if first != repeat:
                    raise ValueError("Edition changed")
                hits += int(hit)
                public.append(schema.project(MODEL, repeat.to_dict(), "report"))
            total = edition.total("appearance", MATCH, "goals")
            if total != sum(row["fields"]["goals"] for row in public):
                raise ValueError("Report total differs from the archive")
            report[name] = public
    return report, hits


def score(rows: Sequence[dict]) -> list[int]:
    sides = {entry["id"]: entry["team"] for entry in lineup()}
    return [
        sum(row["fields"]["goals"] for row in rows if sides[row["key"]["pk"]] == team)
        for team in TEAMS
    ]


def local(name: str, protocol: str) -> str:
    value = os.environ.get(name, "")
    if not re.fullmatch(protocol + r"://127\.0\.0\.1:[0-9]{1,5}/?", value):
        raise ValueError(f"Set {name} to an isolated server on 127.0.0.1 with an explicit port")
    return value


@contextmanager
def lab() -> Iterator[tuple[MongoStore, Redis]]:
    """Create only a disposable test collection. Redis entries expire independently."""
    mongo_url = local("FJELL_MONGO_URL", "mongodb")
    redis_url = local("FJELL_REDIS_URL", "redis")
    with (
        MongoClient(mongo_url, directConnection=True, serverSelectionTimeoutMS=5000) as mongo,
        Redis.from_url(redis_url, socket_timeout=3, socket_connect_timeout=3) as client,
    ):
        collection = mongo.fjell_test.create_collection("match_" + uuid4().hex)
        try:
            store = MongoStore(collection, CODEC)
            store.initialize()
            for item in INITIAL:
                store.create(item)
            yield store, client
        finally:
            collection.drop()


def review(desk: Desk, cache: Redis | None = None) -> dict:
    before = required(desk, APPEARANCES[0])
    revise(desk, before, before.with_fields(goals=0), official=True)
    try:
        revise(desk, before, before.with_fields(goals=2), official=True)
    except Conflict:
        pass
    else:
        raise RuntimeError("An obsolete correction succeeded")
    report, hits = build_report(desk, cache)
    if cache is not None and hits != 2 * len(APPEARANCES):
        raise RuntimeError("Check the isolated Redis service")
    if score(report["whistle"]) != [2, 1] or score(report["review"]) != [1, 1]:
        raise RuntimeError("Unexpected match result")
    return report


def encode(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--lab", action="store_true", help="Use the isolated MongoDB and Redis lab"
    )
    parser.add_argument("--check", action="store_true", help="Compare both checked-in exports")
    parser.add_argument("--lineup", action="store_true", help="Print the public fixture lineup")
    args = parser.parse_args()
    if args.lab:
        with lab() as (desk, cache):
            bundle = review(desk, cache)
    else:
        bundle = review(MemoryStore(INITIAL))
    if args.check:
        if (ROOT / "web/src/cup.json").read_bytes() != (
            ROOT / "fixtures/cup.json"
        ).read_bytes():
            raise SystemExit("Scoreboard domain differs from the source")
        for name, value in (("report", bundle), ("lineup", lineup())):
            if (ROOT / "web/src" / (name + ".json")).read_text() != encode(value):
                raise SystemExit(f"Stale scoreboard {name}")
        print("Verified both editions, 2-1 to 1-1, six players and a refused stale correction.")
        if args.lab:
            print("MongoDB source, two DuckDB editions and twelve Redis hits.")
    else:
        print(encode(lineup() if args.lineup else bundle), end="")


if __name__ == "__main__":
    main()
