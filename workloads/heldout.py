#!/usr/bin/env python3
"""Real programs the cost model is never fitted on. Fixed work per run.

    heldout.py prepare DIR     create the input files once
    heldout.py json            run a pure-interpreter workload (dicts, JSON)
    heldout.py sqlite          run an embedded-database workload
"""
import json
import os
import random
import sqlite3
import sys


def prepare(directory):
    os.makedirs(directory, exist_ok=True)
    rng = random.Random(1)
    words = ["".join(rng.choices("abcdefghijklmnopqrstuvwxyz", k=rng.randint(2, 9)))
             for _ in range(20000)]
    with open(os.path.join(directory, "text"), "w") as f:
        for _ in range(130_000):
            f.write(" ".join(rng.choices(words, k=12)) + "\n")


def run_json():
    rng = random.Random(2)
    obj = {f"k{i}": {"v": [rng.random() for _ in range(8)], "s": "x" * 20} for i in range(300)}
    for _ in range(700):
        obj = json.loads(json.dumps(obj, sort_keys=True, indent=1))


def run_sqlite():
    rng = random.Random(3)
    db = sqlite3.connect(":memory:")
    db.execute("create table t (id integer primary key, a int, b text)")
    db.executemany("insert into t (a, b) values (?, ?)",
                   ((rng.randrange(1000), str(rng.random())) for _ in range(150_000)))
    db.execute("create index i on t (a)")
    for _ in range(30):
        db.execute("select a, count(*), max(b) from t group by a order by 2").fetchall()
        db.execute("select count(*) from t x join t y on x.id = y.a where x.b > '0.5'").fetchall()


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "prepare":
        prepare(sys.argv[2])
    elif cmd in ("json", "sqlite"):
        {"json": run_json, "sqlite": run_sqlite}[cmd]()
    else:
        sys.exit(__doc__)
