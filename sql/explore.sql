-- How many rentals were recorded each year?
SELECT EXTRACT(YEAR FROM rental_date) AS rental_year,
       COUNT(*) AS days_recorded,
       SUM(total_rentals) AS rentals,
       ROUND(AVG(total_rentals), 1) AS daily_average
FROM daily_rentals
GROUP BY rental_year
ORDER BY rental_year;

-- How often do we have fewer than 24 hourly records?
SELECT hours_recorded, COUNT(*) AS number_of_days
FROM daily_rentals
WHERE hours_recorded < 24
GROUP BY hours_recorded
ORDER BY hours_recorded;

-- Show monthly demand alongside the number of days with partial observations.
SELECT DATE_TRUNC('month', rental_date)::date AS rental_month,
       COUNT(*) AS days_recorded,
       COUNT(*) FILTER (WHERE hours_recorded < 24) AS days_with_missing_hours,
       SUM(total_rentals) AS rentals
FROM daily_rentals
GROUP BY rental_month
ORDER BY rental_month;

-- Compare one week with the same weekdays in the previous week.
SELECT today.rental_date, today.total_rentals,
       last_week.total_rentals AS previous_week,
       today.total_rentals - last_week.total_rentals AS difference
FROM daily_rentals AS today
JOIN daily_rentals AS last_week
  ON last_week.rental_date = today.rental_date - 7
WHERE today.rental_date BETWEEN DATE '2012-12-10' AND DATE '2012-12-16'
ORDER BY today.rental_date;
