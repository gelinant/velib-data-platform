select
    bike_name,
    station_id,
    bike_electric,
    bike_rate,
    number_of_rates,
    bike_battery_level,
    bike_block_cause,
    ingested_at as last_seen_at
from {{ ref('stg_bikes') }}
qualify row_number() over (
    partition by bike_name
    order by ingested_at desc, station_id asc
) = 1
