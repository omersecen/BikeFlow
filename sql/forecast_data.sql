-- Each row represents one day to predict. Only earlier days supply rental counts.
WITH history AS (
    SELECT rental_date, is_holiday,
           LAG(rental_date, 7) OVER by_date AS week_start,
           LAG(total_rentals) OVER by_date AS rentals_yesterday,
           LAG(total_rentals, 7) OVER by_date AS rentals_last_week,
           AVG(total_rentals) OVER (
               ORDER BY rental_date ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
           ) AS previous_7_day_mean,
           total_rentals AS target_rentals
    FROM daily_rentals
    WINDOW by_date AS (ORDER BY rental_date)
)
SELECT rental_date, is_holiday,
       EXTRACT(ISODOW FROM rental_date) AS weekday,
       EXTRACT(MONTH FROM rental_date) AS month,
       rentals_yesterday, rentals_last_week, previous_7_day_mean, target_rentals
FROM history
-- Seven rows must also represent seven consecutive calendar days.
WHERE week_start = rental_date - 7
ORDER BY rental_date;
