select
    bike_name,
    count(*) as total_trips,
    countif(is_same_station) as same_station_count,
    safe_divide(countif(is_same_station), count(*)) as same_station_ratio,
    avg(duration_s) as avg_trip_duration_s,
    max(arrival_ts) as last_trip_ts,
    timestamp_diff(
        current_timestamp(), max(arrival_ts), hour
    ) as hours_since_last_trip
from {{ ref('fct_trips') }}
where departure_ts >= timestamp_sub(current_timestamp(), interval 90 day)
group by bike_name
