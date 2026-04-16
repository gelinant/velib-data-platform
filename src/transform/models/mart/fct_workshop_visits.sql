select
    transition_id as visit_id,
    bike_name,
    disappeared_at,
    reappeared_at,
    departure_station_id as station_before_id,
    arrival_station_id as station_after_id,
    gap_duration_s / 3600.0 as gap_hours
from {{ ref('int_bike_transitions') }}
where
    transition_type = 'workshop'

    {% if is_incremental() %}
        and disappeared_at >= (
            select
                timestamp_sub(
                    max(this_table.disappeared_at), interval 7 day
                )
            from {{ this }} as this_table
        )
    {% endif %}
