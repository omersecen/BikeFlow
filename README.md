# BikeFlow

**Ömer Seçen · CMP307 Database Management Systems · Time series forecasting**

How many rentals should a bike sharing service expect tomorrow? I used two years of Capital Bikeshare records from Washington, DC to compare linear regression with a simple rule that repeats last week's count. PostgreSQL prepares the inputs and stores each forecast. A Flask dashboard lets you replay any of the 92 test dates and compare the estimate with the recorded total.

[How it works](docs/workflow.md) · [Architecture](docs/architecture.svg) · [Relational model](docs/er-diagram.svg) · [Postman collection](docs/BikeFlow.postman_collection.json)

![BikeFlow shows 5,000 predicted rentals and 5,532 actual rentals on December 13, 2012](docs/dashboard.jpg)

## Run with Docker

Start Docker Desktop or Docker Engine with the Compose plugin. Use Git to clone the repository. The setup script uses a POSIX shell, curl and OpenSSL. The first run needs internet access to download the data, base images and Python packages.

```sh
git clone https://github.com/omersecen/BikeFlow.git
cd BikeFlow
sh start.sh
```

Open [BikeFlow](http://127.0.0.1:8080/) or [Swagger UI](http://127.0.0.1:8080/docs/). If port 8080 is busy, run `BIKEFLOW_PORT=8081 sh start.sh` and use port 8081 in the links and examples.

On first use, [start.sh](start.sh) creates a random local database password in `.env` and downloads the UCI archive into `data/`. Keep both local. The script builds the web image, starts PostgreSQL, runs the loader and waits for the web service to pass its health check. The loader exits after verifying the import. It is safe to run the script again.

I tested with PostgreSQL 16, Python 3.12, scikit-learn 1.7.2, Flask 3.1.3 and Psycopg 3.2.9 on macOS. See [requirements.txt](requirements.txt), [Dockerfile](Dockerfile) and [compose.yaml](compose.yaml). The web server listens on the host's loopback interface. PostgreSQL stays on the Compose network. This is a local demo with shared history and no sign-in.

## Try a forecast

1. Choose **Dec 13, 2012** and press **Run forecast**. The model estimates 5,000 rentals. The recorded total is 5,532.
2. Move to **Dec 14** and run again. The new inputs now include the 5,532 rentals from Dec 13.
3. Reload the page and open **History**. Both dates remain. Repeat Dec 13 to update its saved time without duplicating the row.
4. Open **Performance** to compare both methods across all 92 days.

The same request works in Swagger, Postman or a terminal.

```sh
curl -X POST http://127.0.0.1:8080/predict \
  -H 'Content-Type: application/json' -d '{"date":"2012-12-13"}'
curl http://127.0.0.1:8080/predictions
docker compose exec -T db psql -U bikeflow -d bikeflow < sql/check_predictions.sql
```

| Method and path | Result |
| --- | --- |
| `POST /predict` | Predict, save and read back one day. Send a JSON date from 2012-10-01 through 2012-12-31. |
| `GET /predictions` | List dates requested for this run, most recent request first. An empty list is expected on first launch. |
| `GET /results` | Return model scores and the 92 evaluation rows. |
| `GET /health` | Check database access and the evaluation row count. |

A malformed date gives HTTP 400. A valid date outside the test period gives HTTP 422. The [OpenAPI file](static/openapi.json) describes the request and response fields.

## What I measured

The loader imported 17,379 hourly rows. On 76 dates the source contained fewer than 24 records. I checked all 731 SQL daily sums against `day.csv`. Every total matched. I kept the recorded hours and left missing hours unexplained.

The first seven days provide history. I trained once on 632 days from January 8, 2011 through September 30, 2012. I then tested one day ahead from October 1 through December 31, 2012. Each new day uses the observed totals available through the previous day. This is a historical replay, so it cannot forecast a date outside the dataset.

| Method | MAE (rentals/day) | RMSE (rentals/day) | Days closer |
| --- | ---: | ---: | ---: |
| Same weekday last week | 1,457.59 | 2,047.17 | 34 |
| Linear regression | 964.47 | 1,287.32 | 58 |

Regression reduced mean absolute error by **33.8%**. Last week's count was closer on December 13. The largest regression error occurred on October 29, when only one hourly row and 22 rentals were recorded. I would check data coverage before relying on a forecast for staffing or bike allocation.

## Verify the project

Run these from the project directory while the application is running.

```sh
docker compose exec -T web python -m unittest discover -s tests -v
docker compose exec -T db psql -U bikeflow -d bikeflow < sql/explore.sql
docker compose exec -T db psql -U bikeflow -d bikeflow < sql/forecast_data.sql
docker compose exec -T web python benchmark.py
```

The integration tests use a separate database schema. They check the split, all 724 input windows, invalid and oversized requests, saved results after restarting the application, the page and API documentation. The [benchmark](benchmark.py) checks that grouping hourly rows and reading precomputed daily totals give identical inputs, then measures query execution time. Timings vary by computer.

Use `docker compose ps -a` and `docker compose logs loader web` to inspect startup. Run `docker compose down` to stop the services and keep the database volume. Keep your `.env` so the next `sh start.sh` uses the same password.

## Inspect one date in PostgreSQL

Start with the December 13 example in the dashboard. Run the query below to see how many hourly observations make up that day's total and how the saved estimate compares with it. The `requested_at` column shows when the date was last requested. Evaluation rows start with a null request time.

```sh
docker compose exec -T db psql -U bikeflow -d bikeflow <<'SQL'
SELECT d.rental_date, d.hours_recorded, d.total_rentals AS actual,
       p.run_id, ROUND(p.forecast::numeric) AS forecast, p.requested_at
FROM daily_rentals AS d
JOIN predictions AS p USING (rental_date)
WHERE d.rental_date = DATE '2012-12-13'
ORDER BY p.run_id DESC;
SQL
```

For a wider check, [explore.sql](sql/explore.sql) reports yearly totals, monthly rental counts and days with missing hourly observations.

## Data source

H. Fanaee-T, [Bike Sharing](https://doi.org/10.24432/C5W894), UCI Machine Learning Repository, 2013. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). I aggregated the hourly counts by date and derived calendar and historical features. The setup script downloads the [original dataset](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset) from UCI.
