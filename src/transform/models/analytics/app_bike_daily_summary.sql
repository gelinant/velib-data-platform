select
    bike_name,
    is_electric,
    toDate(departure_ts) as trip_date,
    count(*) as trip_count,
    sum(distance_m) as total_distance_m,
    sum(duration_s) as total_duration_s,
    avg(duration_s) as avg_duration_s,
    countIf(is_dock_shuffle) as dock_shuffle_count,
    countIf(is_same_station) as same_station_count
from {{ ref('fct_trips') }}

group by bike_name, trip_date, is_electric