#!/usr/bin/env python3
"""ringbuf - Ring buffer log collector.

Collect, tail, and query recent log entries with a fixed-size SQLite ring buffer. Zero deps.
"""

import argparse
import os
import sqlite3
import sys
import time
import json
from datetime import datetime


DB_PATH = os.environ.get("RINGBUF_DB", os.path.expanduser("~/.ringbuf.db"))
MAX_ENTRIES = 10000


def get_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts REAL NOT NULL, channel TEXT DEFAULT 'default',
        level TEXT DEFAULT 'info', message TEXT NOT NULL
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS idx_ts ON entries(ts)")
    db.execute("CREATE INDEX IF NOT EXISTS idx_channel ON entries(channel)")
    db.commit()
    return db


def prune(db, max_entries=MAX_ENTRIES):
    count = db.execute("SELECT COUNT(*) as c FROM entries").fetchone()["c"]
    if count > max_entries:
        db.execute("DELETE FROM entries WHERE id IN (SELECT id FROM entries ORDER BY id LIMIT ?)",
                   (count - max_entries,))
        db.commit()


def cmd_push(args):
    db = get_db()
    ts = time.time()
    msg = " ".join(args.message) if isinstance(args.message, list) else args.message
    db.execute("INSERT INTO entries (ts, channel, level, message) VALUES (?,?,?,?)",
               (ts, args.channel or "default", args.level or "info", msg))
    db.commit()
    prune(db)
    print("OK")


def cmd_tail(args):
    db = get_db()
    n = args.n or 20
    where = "1=1"
    params = []
    if args.channel:
        where += " AND channel=?"
        params.append(args.channel)
    if args.level:
        where += " AND level=?"
        params.append(args.level)
    rows = db.execute(f"SELECT * FROM entries WHERE {where} ORDER BY id DESC LIMIT ?",
                      params + [n]).fetchall()
    for r in reversed(rows):
        dt = datetime.fromtimestamp(r["ts"]).strftime("%H:%M:%S")
        lvl = r["level"].upper()[:4]
        ch = r["channel"]
        print(f"  {dt} [{lvl}] ({ch}) {r['message']}")


def cmd_search(args):
    db = get_db()
    rows = db.execute("SELECT * FROM entries WHERE message LIKE ? ORDER BY id DESC LIMIT ?",
                      (f"%{args.query}%", args.limit or 50)).fetchall()
    for r in rows:
        dt = datetime.fromtimestamp(r["ts"]).strftime("%Y-%m-%d %H:%M:%S")
        print(f"  {dt} [{r['level']}] ({r['channel']}) {r['message']}")
    print(f"\n{len(rows)} matches", file=sys.stderr)


def cmd_stats(args):
    db = get_db()
    total = db.execute("SELECT COUNT(*) as c FROM entries").fetchone()["c"]
    channels = db.execute("SELECT channel, COUNT(*) as c FROM entries GROUP BY channel ORDER BY c DESC").fetchall()
    levels = db.execute("SELECT level, COUNT(*) as c FROM entries GROUP BY level ORDER BY c DESC").fetchall()
    oldest = db.execute("SELECT MIN(ts) as t FROM entries").fetchone()["t"]
    newest = db.execute("SELECT MAX(ts) as t FROM entries").fetchone()["t"]
    print(f"  Total entries: {total}")
    print(f"  Max capacity: {MAX_ENTRIES}")
    if oldest:
        print(f"  Oldest: {datetime.fromtimestamp(oldest).isoformat()}")
        print(f"  Newest: {datetime.fromtimestamp(newest).isoformat()}")
    print(f"\n  Channels:")
    for r in channels:
        print(f"    {r['channel']}: {r['c']}")
    print(f"\n  Levels:")
    for r in levels:
        print(f"    {r['level']}: {r['c']}")


def cmd_export(args):
    db = get_db()
    where = "1=1"
    params = []
    if args.channel:
        where += " AND channel=?"
        params.append(args.channel)
    rows = db.execute(f"SELECT * FROM entries WHERE {where} ORDER BY id", params).fetchall()
    data = [{"ts": r["ts"], "channel": r["channel"], "level": r["level"], "message": r["message"]} for r in rows]
    print(json.dumps(data, indent=2))


def cmd_clear(args):
    db = get_db()
    if args.channel:
        n = db.execute("DELETE FROM entries WHERE channel=?", (args.channel,)).rowcount
    elif args.before:
        cutoff = time.time() - float(args.before) * 3600
        n = db.execute("DELETE FROM entries WHERE ts < ?", (cutoff,)).rowcount
    else:
        n = db.execute("DELETE FROM entries").rowcount
    db.commit()
    print(f"Cleared {n} entries")


def cmd_pipe(args):
    """Read lines from stdin and push them."""
    db = get_db()
    count = 0
    ch = args.channel or "default"
    lvl = args.level or "info"
    for line in sys.stdin:
        line = line.rstrip("\n")
        if not line:
            continue
        db.execute("INSERT INTO entries (ts, channel, level, message) VALUES (?,?,?,?)",
                   (time.time(), ch, lvl, line))
        count += 1
    db.commit()
    prune(db)
    print(f"Pushed {count} entries", file=sys.stderr)


def main():
    p = argparse.ArgumentParser(description="Ring buffer log collector")
    sub = p.add_subparsers(dest="cmd")

    pp = sub.add_parser("push", help="Push a log entry")
    pp.add_argument("message", nargs="+")
    pp.add_argument("-c", "--channel", default="default")
    pp.add_argument("-l", "--level", default="info")

    tp = sub.add_parser("tail", help="Show recent entries")
    tp.add_argument("-n", type=int, default=20)
    tp.add_argument("-c", "--channel")
    tp.add_argument("-l", "--level")

    sp = sub.add_parser("search", help="Search entries")
    sp.add_argument("query")
    sp.add_argument("--limit", type=int, default=50)

    sub.add_parser("stats", help="Buffer statistics")

    ep = sub.add_parser("export", help="Export as JSON")
    ep.add_argument("-c", "--channel")

    cp = sub.add_parser("clear", help="Clear entries")
    cp.add_argument("-c", "--channel")
    cp.add_argument("--before", help="Clear entries older than N hours")

    pip = sub.add_parser("pipe", help="Push lines from stdin")
    pip.add_argument("-c", "--channel", default="default")
    pip.add_argument("-l", "--level", default="info")

    args = p.parse_args()
    if not args.cmd:
        p.print_help()
        sys.exit(1)
    {"push": cmd_push, "tail": cmd_tail, "search": cmd_search, "stats": cmd_stats,
     "export": cmd_export, "clear": cmd_clear, "pipe": cmd_pipe}[args.cmd](args)


if __name__ == "__main__":
    main()
