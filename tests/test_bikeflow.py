"""Integration tests use an isolated schema and the two public source tables."""
import unittest
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

import psycopg
from psycopg import sql

from app import create_app
from model import FEATURES, SQL


class BikeFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use private copies so even an interrupted test cannot edit demo history.
        schema = "test_" + uuid4().hex
        connect = psycopg.connect
        with connect() as db:
            db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        def cleanup():
            with connect() as db:
                db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
        cls.addClassCleanup(cleanup)
        def isolated(**kwargs):
            return connect(options="-c search_path=" + schema, **kwargs)
        with isolated() as db:
            db.execute((SQL / "schema.sql").read_text())
            for table in ("calendar", "hourly_rentals"):
                db.execute(sql.SQL("INSERT INTO {} SELECT * FROM public.{}").format(
                    sql.Identifier(table), sql.Identifier(table)))
        mock = patch("psycopg.connect", side_effect=isolated)
        mock.start()
        cls.addClassCleanup(mock.stop)
        cls.client = create_app().test_client()

    def test_data_and_split(self):
        response = self.client.get("/results").get_json()
        m = response["model"]
        self.assertEqual((m["train_size"], m["test_size"]), (632, 92))
        self.assertEqual(m["train_end"], "2012-09-30")
        self.assertEqual(m["test_start"], "2012-10-01")
        self.assertEqual(len(response["days"]), 92)
        self.assertAlmostEqual(m["mae"], 964.47, places=2)
        self.assertLess(m["rmse"], m["baseline_rmse"])

    def test_features_only_use_earlier_counts(self):
        self.assertNotIn("target_rentals", FEATURES)
        with psycopg.connect() as db:
            totals = dict(db.execute("SELECT rental_date,total_rentals FROM daily_rentals"))
            rows = db.execute("""SELECT rental_date, rentals_yesterday,
                rentals_last_week, previous_7_day_mean FROM forecast_data""").fetchall()
        self.assertEqual(len(rows), 724)
        for day, yesterday, last_week, avg in rows:
            past = [totals[day - timedelta(days=i)] for i in range(1, 8)]
            self.assertEqual((yesterday, last_week), (past[0], past[-1]))
            self.assertAlmostEqual(float(avg), sum(past) / 7)

    def test_invalid_dates(self):
        for payload in [{}, None, {"date": False}, {"date": "2012-11-31"}, {"date": "20121001"}]:
            self.assertEqual(self.client.post("/predict", json=payload).status_code, 400)
        for value in ["2012-09-30", "2013-01-01"]:
            self.assertEqual(self.client.post("/predict", json={"date": value}).status_code, 422)

    def test_save_reload_and_repeat(self):
        for day in ("2012-10-01", "2012-12-31", "2012-12-13", "2012-12-13"):
            response = self.client.post("/predict", json={"date": day})
            self.assertEqual(response.status_code, 200)
        latest = response.get_json()
        self.assertEqual(round(latest["forecast"]), 5000)
        self.assertEqual(latest["actual"], 5532)
        after_restart = create_app().test_client().get("/predictions").get_json()
        self.assertEqual(len(after_restart), 3)
        self.assertEqual(after_restart[0], latest)

    def test_oversized_request_returns_json(self):
        response = self.client.post("/predict", json={
            "date": "2012-12-13", "padding": "x" * 4096
        })
        self.assertEqual(response.status_code, 413)
        self.assertIn("4 KB", response.get_json()["error"])

    def test_ui_and_documentation(self):
        for path in ("/", "/health", "/docs/", "/static/openapi.json"):
            result = self.client.get(path)
            self.assertEqual(result.status_code, 200)
            result.close()
