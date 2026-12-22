"""Rebuild fab_yield.db with equipment, lots, and yield_logs."""

import os
import random
import sqlite3
from datetime import datetime, timedelta

DB_PATH = "fab_yield.db"
PM_DATE = "2026-12-01"
LOT_START = datetime(2026, 10, 1)
LOT_END = datetime(2026, 12, 20)
TARGET_LOGS = 400
NULL_DEFECT_COUNT = 5

STATIONS = {
    "Litho": ["LITHO-01", "LITHO-02", "LITHO-03"],
    "Etch": ["ETCH-01", "ETCH-02", "ETCH-03"],
    "Deposition": ["DEP-01", "DEP-02"],
    "Test": ["TEST-01", "TEST-02"],
}

VENDORS = {
    "Litho": ["ASML", "Nikon"],
    "Etch": ["Lam", "TEL", "AMAT"],
    "Deposition": ["AMAT", "TEL"],
    "Test": ["Advantest", "Teradyne"],
}

NORMAL_DEFECTS = ["SCRATCH", "OPEN", "SHORT", "BRIDGE", "ALIGN", "PARTICLE"]
FAULT_DEFECTS = ["PARTICLE", "PARTICLE", "PARTICLE", "PARTICLE", "SCRATCH", "OPEN"]


def random_date(start, end):
    span = (end - start).days
    return start + timedelta(days=random.randint(0, span))


def dies_from_yield(yield_low, yield_high):
    total = random.randint(480, 820)
    min_good = int(total * yield_low)
    while min_good / total < yield_low:
        min_good += 1
    max_good = int(total * yield_high)
    while max_good / total > yield_high:
        max_good -= 1
    good = random.randint(min_good, max_good)
    bad = total - good
    return good, bad


def rebuild_database():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE equipment (
            equipment_id TEXT PRIMARY KEY,
            station TEXT,
            vendor TEXT,
            last_pm_date TEXT
        );

        CREATE TABLE lots (
            lot_id TEXT PRIMARY KEY,
            product TEXT,
            wafer_count INTEGER,
            start_date TEXT
        );

        CREATE TABLE yield_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            lot_id TEXT,
            equipment_id TEXT,
            test_date TEXT,
            good_dies INTEGER,
            bad_dies INTEGER,
            defect_code TEXT
        );
        """
    )

    equipment_rows = []
    for station, ids in STATIONS.items():
        for equipment_id in ids:
            equipment_rows.append(
                (
                    equipment_id,
                    station,
                    random.choice(VENDORS[station]),
                    PM_DATE,
                )
            )
    cur.executemany(
        "INSERT INTO equipment (equipment_id, station, vendor, last_pm_date) VALUES (?, ?, ?, ?)",
        equipment_rows,
    )

    all_ids = [row[0] for row in equipment_rows]
    idle_ids = set(random.sample(all_ids, 2))
    active_ids = [eid for eid in all_ids if eid not in idle_ids]
    faulty_id = random.choice(active_ids)

    lot_rows = []
    for i in range(1, 121):
        start_date = random_date(LOT_START, LOT_END)
        lot_rows.append(
            (
                f"LOT-{start_date.strftime('%Y%m%d')}-{i:03d}",
                random.choice(["SSD-Ctrl-A", "SSD-Ctrl-B"]),
                random.choice([25, 25, 25, 24, 23]),
                start_date.strftime("%Y-%m-%d"),
            )
        )
    cur.executemany(
        "INSERT INTO lots (lot_id, product, wafer_count, start_date) VALUES (?, ?, ?, ?)",
        lot_rows,
    )

    logs = []
    pm_dt = datetime.strptime(PM_DATE, "%Y-%m-%d")
    lot_end = LOT_END

    while len(logs) < TARGET_LOGS:
        lot_id, _product, _wafers, start_date = random.choice(lot_rows)
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        test_dt = start_dt + timedelta(days=random.randint(0, 4))
        if test_dt > lot_end + timedelta(days=5):
            test_dt = lot_end + timedelta(days=5)

        equipment_id = random.choice(active_ids)
        is_fault_window = equipment_id == faulty_id and test_dt > pm_dt

        if is_fault_window:
            good, bad = dies_from_yield(0.82, 0.88)
            defect_code = random.choice(FAULT_DEFECTS)
        else:
            good, bad = dies_from_yield(0.95, 0.99)
            defect_code = random.choice(NORMAL_DEFECTS)

        logs.append(
            (
                lot_id,
                equipment_id,
                test_dt.strftime("%Y-%m-%d"),
                good,
                bad,
                defect_code,
            )
        )

    null_indexes = random.sample(range(len(logs)), NULL_DEFECT_COUNT)
    for idx in null_indexes:
        row = list(logs[idx])
        row[5] = None
        logs[idx] = tuple(row)

    cur.executemany(
        """
        INSERT INTO yield_logs
            (lot_id, equipment_id, test_date, good_dies, bad_dies, defect_code)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        logs,
    )

    conn.commit()

    for table in ("equipment", "lots", "yield_logs"):
        count = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table}: {count}")

    conn.close()


if __name__ == "__main__":
    rebuild_database()
