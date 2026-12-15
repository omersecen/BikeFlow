"""BikeFlow web page and JSON API."""
from datetime import date, datetime
from decimal import Decimal

import psycopg
from flask import Flask, jsonify, render_template, request
from flask_swagger_ui import get_swaggerui_blueprint
from psycopg.rows import dict_row

from model import FEATURES, TEST_START, input_matrix, prepare


def serialize(row):
    result = {}
    for key, value in row.items():
        if isinstance(value, (date, datetime)):
            value = value.isoformat()
        elif isinstance(value, (Decimal, float)):
            value = round(float(value), 4)
        result[key] = value
    return result


def create_app():
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 4096
    app.register_blueprint(get_swaggerui_blueprint(
        "/docs", "/static/openapi.json",
        config={"app_name": "BikeFlow API", "validatorUrl": None},
    ))
    with psycopg.connect() as db:
        model, run_id = prepare(db)

    def read_predictions(db, history=False, day=None):
        query = """
            SELECT p.rental_date, p.forecast, p.requested_at,
                   d.target_rentals AS actual, d.rentals_last_week AS baseline,
                   d.rentals_yesterday, d.previous_7_day_mean, d.is_holiday
            FROM predictions p
            JOIN forecast_data d USING (rental_date)
            WHERE p.run_id = %s
        """
        params = [run_id]
        if day:
            query += " AND p.rental_date = %s"
            params.append(day)
        if history:
            query += " AND p.requested_at IS NOT NULL ORDER BY p.requested_at DESC"
        else:
            query += " ORDER BY p.rental_date"
        return [serialize(row) for row in db.execute(query, params)]

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.get("/health")
    def health():
        with psycopg.connect() as db:
            count = db.execute("SELECT COUNT(*) FROM predictions WHERE run_id = %s",
                               (run_id,)).fetchone()[0]
        return jsonify(status="ready" if count == 92 else "incomplete"), 200 if count == 92 else 503

    @app.get("/results")
    def results():
        with psycopg.connect(row_factory=dict_row) as db:
            stats = db.execute("SELECT * FROM model_runs WHERE run_id = %s", (run_id,)).fetchone()
            stats.pop("signature")
            return jsonify(model=serialize(stats), days=read_predictions(db))

    @app.get("/predictions")
    def history():
        with psycopg.connect(row_factory=dict_row) as db:
            return jsonify(read_predictions(db, history=True))

    @app.post("/predict")
    def predict():
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not isinstance(body.get("date"), str):
            return jsonify(error="Send a JSON object with a date in YYYY-MM-DD format."), 400
        try:
            day = date.fromisoformat(body["date"])
            if day.isoformat() != body["date"]:
                raise ValueError
        except ValueError:
            return jsonify(error="Use a valid date in YYYY-MM-DD format."), 400
        if not TEST_START <= day <= date(2012, 12, 31):
            return jsonify(error="Select October 1 through December 31, 2012."), 422

        with psycopg.connect(row_factory=dict_row) as db:
            # Only the six input columns reach the model. Look up the actual after saving.
            columns = ", ".join(FEATURES)
            row = db.execute(f"SELECT {columns} FROM forecast_data WHERE rental_date = %s",
                             (day,)).fetchone()
            if not row:
                return jsonify(error="This day needs seven complete days of history."), 422
            value = max(0.0, float(model.predict(input_matrix([row]))[0]))
            db.execute("""
                INSERT INTO predictions (run_id, rental_date, forecast, requested_at)
                VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
                ON CONFLICT (run_id, rental_date) DO UPDATE SET
                    forecast = EXCLUDED.forecast, requested_at = EXCLUDED.requested_at
            """, (run_id, day, value))
            result = read_predictions(db, day=day)[0]
        return jsonify(result)

    @app.errorhandler(psycopg.Error)
    def unavailable(exc):
        app.logger.error("Database request failed (%s)", type(exc).__name__)
        return jsonify(error="Database unavailable. Please try again."), 503

    @app.errorhandler(413)
    def request_too_large(exc):
        return jsonify(error="The request body must be at most 4 KB."), 413

    return app
