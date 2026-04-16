select
    bike_name,
    count(*) as total_trips,
    countif(is_short) as short_trips_count,
    safe_divide(countif(is_short), count(*)) as short_trip_ratio,
    avg(duration_s) as avg_trip_duration_s,
    max(arrival_ts) as last_trip_ts
from {{ ref('fct_trips') }}
group by bike_name
