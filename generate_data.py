#!/usr/bin/env python3
"""
generate_data.py - builds a realistic, made-up dataset for a battery-swapping
network in Delhi NCR over one quarter (1 Jul - 30 Sep 2026), and loads it into
SQLite (data/swap_network.db) and CSV files. No real company's data is used.

How the simulation works:
  * 24 stations in 6 zones, each with a fixed stock of batteries. Four of them
    open during the quarter, in the fast-growing zones (Noida, Gurugram).
  * E-rickshaw drivers swap mostly in the morning and evening; two-wheeler
    delivery riders around lunch and dinner.
  * A returned battery takes 2 hours to charge. If no charged battery is free
    when a driver arrives, the driver waits up to 20 minutes; after that the
    swap is lost (a stock-out).
  * Drivers who hit stock-outs are more likely to stop using the network.

Each driver's day is drawn from its own seeded random stream, so a what-if
run (batteries moved between stations) sees the same demand and differs only
in what the change itself causes.

    python3 generate_data.py             build the data and the database
    python3 generate_data.py --what-if   also re-run the quarter with batteries
                                         moved from idle to busy stations
"""
import csv
import heapq
import math
import random
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

SEED = 2026
START = date(2026, 7, 1)
DAYS = 92                                  # 1 Jul - 30 Sep 2026
OPEN_MIN, CLOSE_MIN = 6 * 60, 23 * 60      # stations open 06:00-23:00
CHARGE_MIN = 120                           # minutes to recharge a battery
MAX_WAIT_MIN = 20                          # drivers leave after waiting longer

PRICE = {"e-rickshaw": 135, "2W delivery": 65}   # rupees per swap (assumed)

# Where new drivers live: share of sign-ups per zone.
ZONE_SHARE = {"East Delhi": 0.17, "West Delhi": 0.14, "North Delhi": 0.13,
              "South Delhi": 0.16, "Noida": 0.21, "Gurugram": 0.19}

# How strongly each kind of location attracts drivers.
AREA_PULL = {"transit hub": 1.6, "market": 1.3, "industrial": 1.0, "residential": 0.7}
AREA_RENT = {"transit hub": 42000, "market": 36000, "industrial": 24000, "residential": 19000}

# Station list: id, zone, area type, batteries, days after 1 Jul it opens.
STATIONS = [
    ("S01", "East Delhi",  "transit hub", 20, 0), ("S02", "East Delhi",  "market",      24, 0),
    ("S03", "East Delhi",  "residential", 30, 0), ("S04", "East Delhi",  "industrial",  16, 0),
    ("S05", "West Delhi",  "transit hub", 30, 0), ("S06", "West Delhi",  "market",      16, 0),
    ("S07", "West Delhi",  "residential", 24, 0), ("S08", "West Delhi",  "industrial",  20, 0),
    ("S09", "North Delhi", "transit hub", 16, 0), ("S10", "North Delhi", "market",      20, 0),
    ("S11", "North Delhi", "residential", 30, 0), ("S12", "North Delhi", "industrial",  24, 0),
    ("S13", "South Delhi", "transit hub", 24, 0), ("S14", "South Delhi", "market",      20, 0),
    ("S15", "South Delhi", "residential", 30, 0), ("S16", "South Delhi", "industrial",  16, 0),
    ("S17", "Noida",       "transit hub", 20, 0), ("S18", "Noida",       "market",      24, 0),
    ("S19", "Noida",       "industrial",  16, 31), ("S20", "Noida",      "residential", 20, 62),
    ("S21", "Gurugram",    "transit hub", 20, 0), ("S22", "Gurugram",    "market",      24, 0),
    ("S23", "Gurugram",    "industrial",  16, 47), ("S24", "Gurugram",   "residential", 20, 76),
]

# Share of each vehicle type's swaps in each hour, 06:00 to 22:00.
HOURLY = {
    "e-rickshaw":  [3, 8, 10, 9, 6, 4, 3, 3, 3, 4, 7, 9, 10, 8, 5, 3, 2],
    "2W delivery": [1, 2, 3, 3, 4, 7, 9, 8, 5, 3, 3, 4, 6, 9, 10, 8, 5],
}
SWAPS_PER_DAY = {"e-rickshaw": ([1, 2, 3], [0.35, 0.50, 0.15]),
                 "2W delivery": ([1, 2], [0.75, 0.25])}

INITIAL_DRIVERS = 1700       # signed up before 1 Jul
NEW_DRIVERS_PER_DAY = 13     # average sign-ups a day
WORKING_DAY_PROB = 0.86      # chance a driver works on a given day
BASE_CHURN = 0.0015          # daily chance a driver stops using the network
CHURN_PER_STOCKOUT = 0.006   # extra daily chance per stock-out in the last 14 days

ASSUMPTIONS = [
    ("price_erickshaw", 135, "Rs per swap", "assumed list price"),
    ("price_2w", 65, "Rs per swap", "assumed list price"),
    ("energy_cost_erickshaw", 40, "Rs per swap", "about 4 kWh at Rs 9/kWh plus charger losses"),
    ("energy_cost_2w", 18, "Rs per swap", "about 1.8 kWh at Rs 9/kWh plus charger losses"),
    ("staff_cost_month", 33000, "Rs per station per month", "two attendants"),
    ("battery_cost_month", 1100, "Rs per battery per month", "lease or depreciation"),
    ("open_hours", 17, "hours a day", "06:00-23:00"),
    ("charge_hours", 2, "hours", "time to recharge one battery"),
]


def poisson(rng, lam):
    """Knuth's method: fine for small averages like 13."""
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def stream(*parts):
    """A random stream that depends only on its labels, e.g. (day, driver)."""
    seed = SEED
    for p in parts:
        seed = seed * 1_000_003 + p
    return random.Random(seed)


def pick_station(rng, zone, day_index, exclude=None):
    options = [s for s in STATIONS
               if s[1] == zone and s[4] <= day_index and s[0] != exclude]
    if not options:
        return exclude
    weights = [AREA_PULL[s[2]] for s in options]
    return rng.choices(options, weights)[0][0]


def make_driver(index, signup_day_index):
    rng = stream(1, index)
    vtype = "e-rickshaw" if rng.random() < 0.55 else "2W delivery"
    zone = rng.choices(list(ZONE_SHARE), list(ZONE_SHARE.values()))[0]
    first_day = max(signup_day_index, 0)
    primary = pick_station(rng, zone, first_day)
    secondary = pick_station(rng, zone, first_day, exclude=primary)
    return {"id": f"D{index:05d}", "index": index, "vehicle_type": vtype, "zone": zone,
            "signup_date": START + timedelta(days=signup_day_index),
            "primary": primary, "secondary": secondary,
            "churn_date": None, "stockout_days": []}


def simulate(batteries):
    """Run the quarter. `batteries` maps station id -> number of batteries."""
    drivers, swaps = [], []
    for i in range(INITIAL_DRIVERS):
        drivers.append(make_driver(i, -stream(2, i).randint(1, 90)))

    for d in range(DAYS):
        day = START + timedelta(days=d)

        # New sign-ups, and drivers who add a station that has just opened.
        for _ in range(poisson(stream(3, d), NEW_DRIVERS_PER_DAY)):
            drivers.append(make_driver(len(drivers), d))
        for sid, zone, _area, _bat, opens in STATIONS:
            if opens == d and d > 0:
                for drv in drivers:
                    if drv["zone"] == zone and drv["churn_date"] is None and drv["signup_date"] < day:
                        if stream(4, d, drv["index"]).random() < 0.4:
                            drv["secondary"] = sid

        # Today's swap requests.
        requests = []
        for drv in drivers:
            if drv["churn_date"] is not None or drv["signup_date"] > day:
                continue
            rng = stream(5, d, drv["index"])
            if rng.random() >= WORKING_DAY_PROB:
                continue
            counts, probs = SWAPS_PER_DAY[drv["vehicle_type"]]
            for _ in range(rng.choices(counts, probs)[0]):
                hour = 6 + rng.choices(range(17), HOURLY[drv["vehicle_type"]])[0]
                minute = hour * 60 + rng.randrange(60)
                station = drv["primary"] if rng.random() < 0.8 else drv["secondary"]
                requests.append((minute, drv["index"], station))
        requests.sort()

        # Serve them. Each station starts the day with every battery charged.
        ready = {s[0]: [OPEN_MIN] * batteries[s[0]] for s in STATIONS if s[4] <= d}
        for minute, idx, sid in requests:
            heap = ready[sid]
            soonest = heap[0]
            drv = drivers[idx]
            if soonest <= minute:                         # a charged battery is free
                heapq.heapreplace(heap, minute + CHARGE_MIN)
                status, wait = "completed", 0
            elif soonest - minute <= MAX_WAIT_MIN:       # wait for the next one
                heapq.heapreplace(heap, soonest + CHARGE_MIN)
                status, wait = "completed", soonest - minute
            else:                                         # none soon enough: lost
                status, wait = "stockout", None
                drv["stockout_days"].append(d)
            swaps.append((day.isoformat(), minute, drv["id"], sid, drv["vehicle_type"],
                          status, wait, PRICE[drv["vehicle_type"]]))

        # Some drivers leave; recent stock-outs make it more likely.
        for drv in drivers:
            if drv["churn_date"] is not None or drv["signup_date"] > day:
                continue
            recent = sum(1 for x in drv["stockout_days"] if d - x < 14)
            hazard = BASE_CHURN + CHURN_PER_STOCKOUT * min(recent, 3)
            if stream(6, d, drv["index"]).random() < hazard:
                drv["churn_date"] = day
    return drivers, swaps


def summarise(drivers, swaps):
    completed = sum(1 for s in swaps if s[5] == "completed")
    stockouts = len(swaps) - completed
    revenue = sum(s[7] for s in swaps if s[5] == "completed")
    active_end = sum(1 for d in drivers if d["churn_date"] is None)
    return {"requests": len(swaps), "completed": completed, "stockouts": stockouts,
            "stockout_rate": stockouts / len(swaps), "revenue": revenue, "active_drivers_end": active_end}


def write_outputs(drivers, swaps, out):
    out.mkdir(exist_ok=True)
    with open(out / "stations.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["station_id", "zone", "area_type", "batteries", "monthly_rent", "open_date"])
        for sid, zone, area, bat, opens in STATIONS:
            w.writerow([sid, zone, area, bat, AREA_RENT[area], (START + timedelta(days=opens)).isoformat()])
    with open(out / "drivers.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["driver_id", "vehicle_type", "home_zone", "signup_date",
                    "primary_station", "churn_date"])
        for d in drivers:
            w.writerow([d["id"], d["vehicle_type"], d["zone"], d["signup_date"].isoformat(),
                        d["primary"], d["churn_date"].isoformat() if d["churn_date"] else ""])
    with open(out / "swaps.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["swap_id", "requested_at", "driver_id", "station_id", "vehicle_type",
                    "status", "wait_min", "price_rs"])
        for i, (day, minute, did, sid, vt, status, wait, price) in enumerate(swaps, 1):
            w.writerow([i, f"{day} {minute // 60:02d}:{minute % 60:02d}", did, sid, vt,
                        status, "" if wait is None else wait, price])

    db = out / "swap_network.db"
    db.unlink(missing_ok=True)
    con = sqlite3.connect(db)
    con.executescript("""
        CREATE TABLE stations (station_id TEXT PRIMARY KEY, zone TEXT, area_type TEXT,
                               batteries INTEGER, monthly_rent INTEGER, open_date TEXT);
        CREATE TABLE drivers  (driver_id TEXT PRIMARY KEY, vehicle_type TEXT, home_zone TEXT,
                               signup_date TEXT, primary_station TEXT, churn_date TEXT);
        CREATE TABLE swaps    (swap_id INTEGER PRIMARY KEY, requested_at TEXT, driver_id TEXT,
                               station_id TEXT, vehicle_type TEXT, status TEXT,
                               wait_min INTEGER, price_rs INTEGER);
        CREATE TABLE assumptions (name TEXT PRIMARY KEY, value REAL, unit TEXT, note TEXT);
    """)
    for table in ("stations", "drivers", "swaps"):
        with open(out / f"{table}.csv") as f:
            rows = list(csv.reader(f))
        marks = ",".join("?" * len(rows[0]))
        con.executemany(f"INSERT INTO {table} VALUES ({marks})",
                        [[None if v == "" else v for v in r] for r in rows[1:]])
    con.executemany("INSERT INTO assumptions VALUES (?,?,?,?)", ASSUMPTIONS)
    con.execute("CREATE INDEX idx_swaps_station ON swaps(station_id, requested_at)")
    con.execute("CREATE INDEX idx_swaps_driver ON swaps(driver_id)")
    con.commit()
    con.close()


def plan_rebalance(swaps):
    """Move 6 batteries out of each quiet, well-stocked station and give them,
    in turn, to the stations losing the most swaps."""
    by_station = {}
    for s in swaps:
        rec = by_station.setdefault(s[3], [0, 0])
        rec[0] += 1
        rec[1] += s[5] == "stockout"
    open_days = {sid: DAYS - opens for sid, _z, _a, _b, opens in STATIONS}
    util = {}
    for sid, _z, _a, bat, _o in STATIONS:
        done = by_station[sid][0] - by_station[sid][1]
        util[sid] = done / open_days[sid] / (bat * (CLOSE_MIN - OPEN_MIN) / CHARGE_MIN)
    donors = [s for s in STATIONS if util[s[0]] < 0.45 and s[3] >= 24]
    takers = sorted(STATIONS, key=lambda s: -by_station[s[0]][1])[:len(donors)]
    batteries = {s[0]: s[3] for s in STATIONS}
    for donor, taker in zip(donors, takers):
        batteries[donor[0]] -= 6
        batteries[taker[0]] += 6
    moves = [(dn[0], tk[0], 6) for dn, tk in zip(donors, takers)]
    return batteries, moves


def main():
    base_batteries = {s[0]: s[3] for s in STATIONS}
    drivers, swaps = simulate(base_batteries)
    out = Path(__file__).parent / "data"
    write_outputs(drivers, swaps, out)
    base = summarise(drivers, swaps)
    print(f"stations {len(STATIONS)}, drivers {len(drivers)}, swap requests {base['requests']:,}")
    print(f"completed {base['completed']:,}, stock-outs {base['stockouts']:,} "
          f"({base['stockout_rate']:.1%}), revenue Rs {base['revenue']:,}")

    if "--what-if" in sys.argv:
        batteries, moves = plan_rebalance(swaps)
        drivers2, swaps2 = simulate(batteries)
        alt = summarise(drivers2, swaps2)
        with open(out / "what_if_rebalance.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["metric", "current", "after_rebalance", "change"])
            for key in ("requests", "completed", "stockouts", "revenue", "active_drivers_end"):
                w.writerow([key, base[key], alt[key], alt[key] - base[key]])
            w.writerow(["stockout_rate", round(base["stockout_rate"], 4),
                        round(alt["stockout_rate"], 4),
                        round(alt["stockout_rate"] - base["stockout_rate"], 4)])
        with open(out / "what_if_moves.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["from_station", "to_station", "batteries"])
            w.writerows(moves)
        print("\nwhat-if: move batteries from quiet to busy stations")
        for dn, tk, n in moves:
            print(f"  {n} batteries {dn} -> {tk}")
        print(f"  stock-outs {base['stockouts']:,} -> {alt['stockouts']:,}, "
              f"revenue Rs {base['revenue']:,} -> Rs {alt['revenue']:,} "
              f"(+Rs {alt['revenue'] - base['revenue']:,} over the quarter), "
              f"active drivers at the end {base['active_drivers_end']:,} -> {alt['active_drivers_end']:,}")


if __name__ == "__main__":
    main()
