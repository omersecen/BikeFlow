# How BikeFlow makes and saves a forecast

I used three Docker Compose services on one computer. The loader and web application use the same Python image. Only the loader can read the UCI archive. The web application gets its training data and prediction inputs from PostgreSQL.

![Data import, training and request flow](architecture.svg)

## 1. Import and verify the observations

[load_data.py](../load_data.py) reads the calendar and reference totals from `day.csv` and the hourly rental counts from `hour.csv`. The loader inserts both sets of records in one transaction. It skips existing keys on repeated imports and checks the count of hourly rows and every daily total before committing. A failed check rolls back the transaction.

The [source schema](../sql/schema.sql) has one calendar row per date. The holiday flag depends on the date alone, so I store it once in `calendar`. The number of rentals depends on both the date and hour. A composite primary key on `hourly_rentals` enforces this and gives an index that starts with the date. The `daily_rentals` view joins the two tables and returns the observed hour count and total rentals for each date.

![Keys and relationships of the four PostgreSQL tables](er-diagram.svg)

## 2. Build the inputs in SQL

The [forecast query](../sql/forecast_data.sql) creates a row for each day with a full week of history. The window for the average stops at the previous row. The date check also requires seven consecutive calendar days.

```sql
LAG(total_rentals) OVER by_date AS rentals_yesterday,
LAG(total_rentals, 7) OVER by_date AS rentals_last_week,
AVG(total_rentals) OVER (
    ORDER BY rental_date ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
) AS previous_7_day_mean
```

For Thursday, December 13, 2012, the model can use Wednesday's 5,319 rentals, the previous Thursday's 5,375, the preceding week's mean of 5,026.14, the weekday, month and holiday flag. The actual total of 5,532 is reserved for evaluation. Using the day's casual and registered counts would reveal the answer.

## 3. Train once and compare 92 one-day forecasts

At web startup, [model.py](../model.py) creates the `forecast_data` view and reads its 724 rows in date order. The first 632 rows train a linear regression. I one-hot encode weekday and month, drop one reference category from each and pass the other four inputs through as numbers. I limit estimates to zero or above.

I compare each of the 92 later estimates with the observed count and a baseline that repeats the previous week's count. The model stays fixed. Each day's calculation can use actual counts up to the previous evening. The test measures one-day forecasts across three months.

The [result tables](../sql/results.sql) keep the model settings and scores separate from the daily predictions. A signature identifies a run with the same data, feature list, split and model version. Evaluation creates a prediction per date with a null `requested_at`. Starting the same experiment again updates forecasts and preserves any existing request times.

## 4. Request a forecast and read it back

```mermaid
sequenceDiagram
    participant User as Dashboard or Swagger
    participant API as Flask
    participant DB as PostgreSQL
    participant Model as Linear regression
    User->>API: POST /predict with a date
    API->>DB: Select six inputs for that date
    DB-->>API: Calendar information and earlier counts
    API->>Model: Predict from the six inputs
    Model-->>API: Estimated rentals
    API->>DB: Save forecast and request time for run and date
    API->>DB: Join stored forecast with daily observations
    DB-->>API: Forecast, actual, baseline and saved time
    API-->>User: JSON response
    User->>API: GET /predictions
    API->>DB: Read requested dates in reverse request order
    DB-->>API: Saved rows
    API-->>User: History
```

The [Flask API](../app.py) uses HTTP and JSON with the browser. It runs parameterized SQL through Psycopg over TCP on the internal Docker network. An insert with `ON CONFLICT (run_id, rental_date) DO UPDATE` refreshes the selected prediction. The write and read run in the same transaction. A partial index on `(run_id, requested_at DESC)` covers rows with a request time. [Check the saved values in SQL](../sql/check_predictions.sql).

## 5. Compare the cost of two data structures

I ran the same feature query with the daily view and with a temporary table of precomputed days. [benchmark.py](../benchmark.py) first checks every output row, then alternates the two queries using `EXPLAIN (ANALYZE, TIMING OFF, FORMAT JSON)`. After four warm-ups per query I recorded the median of 31 measurements each.

| Local measurement | Time |
| --- | ---: |
| Group hourly observations on each query | 2.492 ms |
| Read the precomputed daily rows | 0.594 ms |
| Create and analyze the temporary table once, measured separately | 4.867 ms |

All 724 rows matched. The temporary table saved time on repeated queries, but it would need refreshing as the source changed. I kept the view for this small dataset. The [setup and verification commands](../README.md) reproduce the experiment on another computer.
