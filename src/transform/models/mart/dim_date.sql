select
    date_day,
    toYear(date_day) as year,
    toMonth(date_day) as month,
    toDayOfMonth(date_day) as day,
    toDayOfWeek(date_day) as day_of_week,
    formatDateTime(date_day, '%W') as day_name,
    toDayOfWeek(date_day) in (6, 7) as is_weekend
from (
    select
        arrayJoin(arrayMap(
            i -> addDays(toDate('2025-01-01'), toInt64(i)),
            range(
                0,
                toInt64(dateDiff(
                    'day',
                    toDate('2025-01-01'),
                    addDays(toDate(now()), 1)
                ))
            )
        )) as date_day
)