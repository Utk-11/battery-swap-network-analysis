#!/usr/bin/env python3
"""
run_queries.py - runs every query in sql/ against data/swap_network.db, prints
each result as a table and saves it as a CSV in results/.

    python3 run_queries.py            all queries
    python3 run_queries.py 02         just the queries whose file name starts with 02

On a Mac you can also run one query with the built-in sqlite3 tool:
    sqlite3 -header -column data/swap_network.db < sql/02_station_utilisation.sql
"""
import csv
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).parent


def show(headers, rows):
    widths = [max(len(str(h)), *(len(str(r[i])) for r in rows)) if rows else len(str(h))
              for i, h in enumerate(headers)]
    print("  ".join(str(h).ljust(w) for h, w in zip(headers, widths)))
    print("  ".join("-" * w for w in widths))
    for r in rows[:30]:
        print("  ".join(str(v).ljust(w) for v, w in zip(r, widths)))
    if len(rows) > 30:
        print(f"... {len(rows) - 30} more rows (full result in results/)")


def main():
    db = ROOT / "data" / "swap_network.db"
    if not db.exists():
        sys.exit("data/swap_network.db not found: run  python3 generate_data.py  first")
    con = sqlite3.connect(db)
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    prefix = sys.argv[1] if len(sys.argv) > 1 else ""
    for path in sorted((ROOT / "sql").glob(f"{prefix}*.sql")):
        sql = path.read_text()
        cur = con.execute(sql)
        headers = [d[0] for d in cur.description]
        rows = cur.fetchall()
        title = next(line for line in sql.splitlines() if line.startswith("--"))
        print("\n" + title.lstrip("- ").strip())
        show(headers, rows)
        with open(out / f"{path.stem}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(headers)
            w.writerows(rows)
    con.close()


if __name__ == "__main__":
    main()
