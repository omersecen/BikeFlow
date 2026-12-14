"""Compare the same feature query with and without precomputed daily totals."""
from pathlib import Path
from statistics import median
from time import perf_counter

import psycopg


def benchmark():
    query = (Path(__file__).parent / "sql" / "forecast_data.sql").read_text()
    queries = [query, query.replace("FROM daily_rentals", "FROM cached_days")]
    with psycopg.connect() as db:
        start = perf_counter()
        db.execute("CREATE TEMP TABLE cached_days AS SELECT * FROM daily_rentals")
        db.execute("ANALYZE cached_days")
        setup = (perf_counter() - start) * 1000
        rows = db.execute(queries[0]).fetchall()
        if rows != db.execute(queries[1]).fetchall():
            raise ValueError("The two queries returned different results.")

        timings = [[], []]
        for i in range(35):
            for j in ([0, 1] if i % 2 == 0 else [1, 0]):
                plan = db.execute("EXPLAIN (ANALYZE, TIMING OFF, FORMAT JSON) " + queries[j])
                elapsed = plan.fetchone()[0][0]["Execution Time"]
                if i >= 4:  # Four warm-up runs per query
                    timings[j].append(elapsed)

    print(f"Identical results for {len(rows)} rows. Median of 31 runs per query.")
    print(f"Group hourly rows each time: {median(timings[0]):.3f} ms")
    print(f"Read precomputed days:       {median(timings[1]):.3f} ms")
    print(f"One-time build and ANALYZE:  {setup:.3f} ms (wall time)")


if __name__ == "__main__":
    benchmark()
