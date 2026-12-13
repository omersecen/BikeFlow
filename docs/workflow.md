# How BikeFlow uses the database

## What runs now

I run the Python loader and PostgreSQL on one computer with Docker Compose.
The loader reads the UCI files once. I use the hourly counts to calculate
daily demand and the daily file to check the result.

```mermaid
flowchart TD
    A["hour.csv and day.csv"] --> B["Python loader"]
    B -->|INSERT| C[("PostgreSQL")]
    C --> D["daily_rentals view"]
    D -->|Check totals| B
    D --> E["forecast_data.sql"]
    E --> F["724 dates with a full week of history"]
```

If a daily total differs, the loader rolls back the import. The forecast
query reads directly from PostgreSQL. The holiday, weekday and month are
known before the day starts. The rental counts used as inputs all come
from earlier dates.

## How I plan to make and save a prediction

The model, API and web page are the next parts of the project. I plan to
use the last three months of 2012 to test one day at a time. After each day,
its actual count becomes available for the next forecast.

```mermaid
sequenceDiagram
    participant Web as Web page
    participant API as Flask API
    participant DB as PostgreSQL
    participant Model as Regression model
    API->>DB: Select training rows through September 2012
    DB-->>API: Historical inputs and targets
    API->>Model: Fit the model once
    Web->>API: POST /predict with a test date
    API->>DB: Select inputs for this date
    DB-->>API: Calendar fields and past counts
    API->>Model: Predict using these inputs
    Model-->>API: Estimated rentals
    API->>DB: Insert the date, model ID and prediction
    DB-->>API: Saved prediction
    API-->>Web: Show the estimate
    Web->>API: GET /predictions
    API->>DB: Join saved predictions with daily totals
    DB-->>API: Predictions and actual counts
    API-->>Web: Show the history and errors
```

The page will send HTTP requests and receive JSON. Flask will use Psycopg
to run SQL over the Docker network. I will check the API in Postman and
compare the model with the previous week's count using MAE and RMSE.
