with base as (
    select
        bike_name,
        station_id,
        ingested_at,
        bike_electric
    from {{ ref('stg_bikes') }}
    where
        station_id is not null

        {% if is_incremental() %}
            and ingested_at >= (
                select
                    timestamp_sub(
                        max(this_table.ingested_at), interval 7 day
                    )
                from {{ this }} as this_table
            )
        {% endif %}
)

select
    bike_name,
    station_id,
    ingested_at,
    bike_electric,
    lag(station_id) over w as prev_station_id,
    lag(ingested_at) over w as prev_ingested_at,
    lead(station_id) over w as next_station_id,
    lead(ingested_at) over w as next_ingested_at
from base
window w as (partition by bike_name order by ingested_at)
