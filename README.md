# BikeFlow

**Ömer Seçen** · CMP307 Database Management Systems

Can I predict how many bikes people will rent tomorrow using past rentals?
I started with two years of Capital Bikeshare data from Washington, D.C.
This first part loads the records into PostgreSQL and checks the daily totals.

## Database design

I put the holiday flag in `calendar` because it applies to the whole day.
In `hourly_rentals`, a date and an hour together identify one record.
The `daily_rentals` view joins the tables and adds up the rentals for each day.

```mermaid
erDiagram
    calendar ||--o{ hourly_rentals : has
    calendar {
        date rental_date PK
        boolean is_holiday
    }
    hourly_rentals {
        date rental_date PK, FK
        smallint rental_hour PK
        integer rental_count
    }
```

## Run the first part

I used Docker Compose on macOS. Run these commands in the project folder.
The first command creates a local database password if you don't have one yet.

```sh
test -f .env || echo "POSTGRES_PASSWORD=$(openssl rand -hex 24)" > .env
mkdir -p data
curl -fL 'https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip' -o data/bike-sharing.zip
docker compose up -d --wait db
docker compose run --rm --build loader
docker compose exec -T db psql -U bikeflow -d bikeflow < sql/explore.sql
```

The loader reads the hourly counts from `hour.csv`. It compares the totals
calculated by PostgreSQL with `day.csv` before saving the changes.
Running it twice skips records that already exist.

## First results

| Year | Days | Total rentals | Average per day |
| --- | ---: | ---: | ---: |
| 2011 | 365 | 1,243,103 | 3,405.8 |
| 2012 | 366 | 2,049,576 | 5,599.9 |

I found 17,379 hourly records. On 76 days there were fewer than 24 entries,
so I checked all 731 daily totals against the original file. They all matched.

My next step is to compare a regression model with a simple guess that uses
the rental count from the same weekday one week earlier.

To stop the containers and keep the database, run `docker compose down`.

## Data source

H. Fanaee-T, [Bike Sharing](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset),
UCI Machine Learning Repository, 2013. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
