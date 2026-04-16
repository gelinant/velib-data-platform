select
    date_day,
    extract(year from date_day) as year,
    extract(month from date_day) as month,
    extract(day from date_day) as day,
    extract(dayofweek from date_day) as day_of_week,
    format_date('%A', date_day) as day_name,
    extract(dayofweek from date_day) in (1, 7) as is_weekend
from unnest(
    generate_date_array(
        '2025-01-01',
        date_add(current_date(), interval 1 day),
        interval 1 day
    )
) as date_day
