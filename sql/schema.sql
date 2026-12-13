CREATE TABLE calendar (
    rental_date DATE PRIMARY KEY,
    is_holiday BOOLEAN NOT NULL
);

CREATE TABLE hourly_rentals (
    rental_date DATE REFERENCES calendar(rental_date),
    rental_hour SMALLINT CHECK (rental_hour BETWEEN 0 AND 23),
    rental_count INTEGER NOT NULL CHECK (rental_count >= 0),
    PRIMARY KEY (rental_date, rental_hour)
);

-- A date can have fewer than 24 records in the original dataset.
CREATE VIEW daily_rentals AS
SELECT c.rental_date, c.is_holiday,
       COUNT(*) AS hours_recorded,
       SUM(h.rental_count) AS total_rentals
FROM calendar AS c
JOIN hourly_rentals AS h ON h.rental_date = c.rental_date
GROUP BY c.rental_date, c.is_holiday;
