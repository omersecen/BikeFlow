import csv
from datetime import date
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile

import psycopg


def read_rows(archive, filename):
    with TextIOWrapper(archive.open(filename), encoding="utf-8-sig") as file:
        yield from csv.DictReader(file)


def main():
    source = Path("/data/bike-sharing.zip")
    if not source.is_file():
        raise SystemExit("Download the UCI dataset to data/bike-sharing.zip first.")

    with ZipFile(source) as archive:
        days = []
        expected = {}
        for row in read_rows(archive, "day.csv"):
            day = date.fromisoformat(row["dteday"])
            days.append((day, bool(int(row["holiday"]))))
            expected[day] = int(row["cnt"])

        hours = [
            (date.fromisoformat(row["dteday"]), int(row["hr"]), int(row["cnt"]))
            for row in read_rows(archive, "hour.csv")
        ]

    if len(days) != 731 or len(hours) != 17379:
        raise ValueError("The number of rows differs from the original UCI files.")

    # Both tables are loaded in one transaction. A failed check rolls it back.
    with psycopg.connect() as conn, conn.cursor() as cur:
        cur.executemany("""
            INSERT INTO calendar (rental_date, is_holiday) VALUES (%s, %s)
            ON CONFLICT (rental_date) DO NOTHING
        """, days)
        cur.executemany("""
            INSERT INTO hourly_rentals (rental_date, rental_hour, rental_count)
            VALUES (%s, %s, %s)
            ON CONFLICT (rental_date, rental_hour) DO NOTHING
        """, hours)

        # day.csv is a reference for checking the SQL sums.
        cur.execute("SELECT rental_date, total_rentals FROM daily_rentals")
        actual = dict(cur.fetchall())
        cur.execute("SELECT COUNT(*) FROM hourly_rentals")
        count = cur.fetchone()[0]
        if count != len(hours) or actual != expected:
            raise ValueError("Check the hourly data. The counts or daily totals differ.")

    print(f"Verified {count:,} hourly records and {len(actual)} daily totals.")


if __name__ == "__main__":
    main()
