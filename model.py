"""Train on earlier dates and evaluate one day ahead using PostgreSQL data."""
import hashlib
from datetime import date
from pathlib import Path

import numpy as np
from psycopg.rows import dict_row
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder

SQL = Path(__file__).parent / "sql"
TEST_START = date(2012, 10, 1)
# This list is also the SQL projection for a single prediction.
FEATURES = ["weekday", "month", "is_holiday", "rentals_yesterday",
            "rentals_last_week", "previous_7_day_mean"]


def input_matrix(rows):
    return np.array([[float(row[key]) for key in FEATURES] for row in rows])


def fit(rows):
    train = [r for r in rows if r["rental_date"] < TEST_START]
    test = [r for r in rows if r["rental_date"] >= TEST_START]
    if len(train) != 632 or len(test) != 92:
        raise ValueError("Inconsistent calendar. Load the complete Bike Sharing dataset.")

    # Month and weekday are categories. Keep the four other columns numeric.
    encode = ColumnTransformer(
        [("calendar", OneHotEncoder(drop="first", sparse_output=False), [0, 1])],
        remainder="passthrough",
    )
    model = make_pipeline(encode, LinearRegression())
    model.fit(input_matrix(train), [r["target_rentals"] for r in train])

    # The SQL window ends one day before each target, even in the test period.
    forecasts = model.predict(input_matrix(test)).clip(min=0)
    actual = [row["target_rentals"] for row in test]
    baseline = [row["rentals_last_week"] for row in test]
    stats = {
        "model_name": "Linear regression",
        "train_start": train[0]["rental_date"], "train_end": train[-1]["rental_date"],
        "test_start": test[0]["rental_date"], "test_end": test[-1]["rental_date"],
        "train_size": len(train), "test_size": len(test),
        "mae": mean_absolute_error(actual, forecasts),
        "rmse": root_mean_squared_error(actual, forecasts),
        "baseline_mae": mean_absolute_error(actual, baseline),
        "baseline_rmse": root_mean_squared_error(actual, baseline),
    }
    return model, stats, [(r["rental_date"], float(p)) for r, p in zip(test, forecasts)]


def prepare(conn):
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute((SQL / "results.sql").read_text())
        query = (SQL / "forecast_data.sql").read_text()
        cur.execute("CREATE OR REPLACE VIEW forecast_data AS " + query)
        cur.execute("SELECT * FROM forecast_data ORDER BY rental_date")
        rows = cur.fetchall()
        model, stats, predictions = fit(rows)
        # Restarting the same experiment should preserve the user's saved dates.
        fingerprint = repr((rows, TEST_START, FEATURES, "linear-v1")).encode()
        signature = hashlib.sha256(fingerprint).hexdigest()
        cur.execute("""
            INSERT INTO model_runs
                (signature, model_name, train_start, train_end, test_start, test_end,
                 train_size, test_size, mae, rmse, baseline_mae, baseline_rmse)
            VALUES (%(signature)s, %(model_name)s, %(train_start)s, %(train_end)s,
                    %(test_start)s, %(test_end)s, %(train_size)s, %(test_size)s,
                    %(mae)s, %(rmse)s, %(baseline_mae)s, %(baseline_rmse)s)
            ON CONFLICT (signature) DO UPDATE SET
                mae = EXCLUDED.mae, rmse = EXCLUDED.rmse,
                baseline_mae = EXCLUDED.baseline_mae, baseline_rmse = EXCLUDED.baseline_rmse
            RETURNING run_id
        """, dict(stats, signature=signature))
        run_id = cur.fetchone()["run_id"]
        cur.executemany("""
            INSERT INTO predictions (run_id, rental_date, forecast) VALUES (%s, %s, %s)
            ON CONFLICT (run_id, rental_date) DO UPDATE SET forecast = EXCLUDED.forecast
        """, [(run_id, day, value) for day, value in predictions])
    return model, run_id
