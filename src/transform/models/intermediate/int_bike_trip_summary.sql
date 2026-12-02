select
    bike_name,
    count(*) as total_trips,
    countIf(is_same_station) as same_station_count,
    if(count(*) = 0, 0.0, countIf(is_same_station) / count(*)) as same_station_ratio,
    avg(duration_s) as avg_trip_duration_s,
    max(arrival_ts) as last_trip_ts,
    dateDiff('hour', max(arrival_ts), now()) as hours_since_last_trip
from {{ ref('fct_trips') }}
where departure_ts >= now() - toIntervalDay(90)
group by bike_name