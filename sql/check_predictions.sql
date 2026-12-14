-- Run this after pressing Run forecast on the page or POST /predict in Swagger.
SELECT p.rental_date, r.model_name,
       ROUND(p.forecast::numeric, 2) AS predicted,
       d.total_rentals AS actual,
       ROUND(ABS(p.forecast - d.total_rentals)::numeric, 2) AS absolute_error,
       p.requested_at
FROM predictions p
JOIN model_runs r USING (run_id)
JOIN daily_rentals d USING (rental_date)
WHERE p.requested_at IS NOT NULL
ORDER BY p.requested_at DESC
LIMIT 10;
