import os

import clickhouse_connect
import streamlit as st


@st.cache_resource
def get_client():
    return clickhouse_connect.get_client(
        host=os.environ.get("VELIB_CH_HOST", "clickhouse"),
        port=int(os.environ.get("VELIB_CH_PORT", "8123")),
        username=os.environ.get("VELIB_CH_USER", "default"),
        password=os.environ.get("VELIB_CH_PASSWORD", ""),
        database=os.environ.get("VELIB_CH_DB", "velib"),
        secure=False,
    )


def _run(sql: str, params: dict | None = None) -> list[dict]:
    result = get_client().query(sql, parameters=params or {})
    columns = result.column_names
    return [dict(zip(columns, row)) for row in result.result_rows]


@st.cache_data(ttl=300)
def daily_kpis(days: int = 30) -> list[dict]:
    return _run(
        """
        SELECT *
        FROM analytics_velib.app_daily_kpis
        WHERE metric_date >= now() - toIntervalDay({days:Int32})
        ORDER BY metric_date DESC
        """,
        {"days": days},
    )


@st.cache_data(ttl=300)
def latest_kpi() -> dict | None:
    rows = _run("""
        SELECT *
        FROM analytics_velib.app_daily_kpis
        ORDER BY metric_date DESC
        LIMIT 1
    """)
    return rows[0] if rows else None


@st.cache_data(ttl=300)
def worst_bikes(limit: int = 20) -> list[dict]:
    return _run(
        """
        SELECT
            h.bike_name,
            h.bike_electric,
            h.total_trips,
            h.health_score,
            h.unhealthy_rank,
            h.battery_score,
            h.rating_score,
            h.same_station_score,
            h.idle_score,
            h.block_score,
            cs.station_name,
            cs.bike_block_cause,
            cs.latitude,
            cs.longitude
        FROM mart_velib.agg_bike_health_ranking AS h
        LEFT JOIN analytics_velib.app_bike_current_state AS cs
            USING (bike_name)
        ORDER BY h.unhealthy_rank ASC
        LIMIT {limit:Int32}
        """,
        {"limit": limit},
    )


@st.cache_data(ttl=300)
def fleet_health() -> dict | None:
    rows = _run("""
        SELECT
            COUNT(*) AS total_fleet,
            countIf(bike_block_cause IS NOT NULL) AS blocked,
            countIf(bike_block_cause IS NULL) AS available,
            round(
                countIf(bike_block_cause IS NOT NULL)
                / COUNT(*) * 100, 1
            ) AS pct_blocked,
            countIf(bike_electric) AS electric_total,
            countIf(
                bike_electric AND bike_block_cause IS NOT NULL
            ) AS electric_blocked
        FROM analytics_velib.app_bike_current_state
    """)
    return rows[0] if rows else None


@st.cache_data(ttl=300)
def block_causes() -> list[dict]:
    return _run("""
        SELECT
            bike_block_cause,
            COUNT(*) AS bikes,
            round(COUNT(*) / SUM(COUNT(*)) OVER() * 100, 1) AS pct
        FROM analytics_velib.app_bike_current_state
        WHERE bike_block_cause IS NOT NULL
        GROUP BY bike_block_cause
        ORDER BY bikes DESC
    """)


@st.cache_data(ttl=300)
def hourly_pattern() -> list[dict]:
    return _run("""
        SELECT
            toHour(departure_ts) AS hour,
            COUNT(*) AS movements,
            countIf(NOT is_same_station) AS real_trips,
            round(
                countIf(is_dock_shuffle) / COUNT(*) * 100, 1
            ) AS pct_dock_shuffle,
            round(avg(
                if(NOT is_same_station, duration_s / 60.0, NULL)
            ), 1) AS avg_trip_min,
            round(avg(
                if(NOT is_same_station, distance_m, NULL)
            ), 0) AS avg_distance_m
        FROM mart_velib.fct_trips
        WHERE departure_ts >= now() - toIntervalDay(7)
        GROUP BY hour
        ORDER BY hour
    """)


@st.cache_data(ttl=300)
def top_stations_volatile(limit: int = 10) -> list[dict]:
    return _run(
        """
        SELECT
            v.station_id,
            s.station_name,
            round(v.avg_fill_ratio, 3) AS avg_fill,
            round(v.stddev_fill_ratio, 3) AS stddev,
            round(v.pct_empty * 100, 1) AS pct_empty,
            round(v.pct_full * 100, 1) AS pct_full,
            s.latitude,
            s.longitude
        FROM analytics_velib.app_station_volatility AS v
        JOIN staging_velib.stg_stations AS s USING (station_id)
        ORDER BY v.volatility_rank ASC
        LIMIT {limit:Int32}
        """,
        {"limit": limit},
    )


@st.cache_data(ttl=300)
def top_stations_stable(limit: int = 10) -> list[dict]:
    return _run(
        """
        SELECT
            v.station_id,
            s.station_name,
            round(v.avg_fill_ratio, 3) AS avg_fill,
            round(v.stddev_fill_ratio, 3) AS stddev,
            round(v.pct_empty * 100, 1) AS pct_empty,
            round(v.pct_full * 100, 1) AS pct_full,
            s.latitude,
            s.longitude
        FROM analytics_velib.app_station_volatility AS v
        JOIN staging_velib.stg_stations AS s USING (station_id)
        ORDER BY v.stability_rank ASC
        LIMIT {limit:Int32}
        """,
        {"limit": limit},
    )


@st.cache_data(ttl=300)
def bike_of_the_day() -> dict | None:
    rows = _run("""
        SELECT
            b.bike_name,
            b.trip_count,
            round(b.total_distance_m) AS total_distance_m,
            round(b.total_duration_s / 3600, 1) AS total_hours,
            b.is_electric,
            cs.station_name,
            cs.latitude,
            cs.longitude
        FROM analytics_velib.app_bike_daily_summary AS b
        LEFT JOIN analytics_velib.app_bike_current_state AS cs
            USING (bike_name)
        WHERE b.trip_date = toDate(now()) - 1
            AND NOT b.is_electric
        ORDER BY b.total_distance_m DESC
        LIMIT 1
    """)
    return rows[0] if rows else None


@st.cache_data(ttl=300)
def voyageur_sedentaire(
    top_voyageurs: int = 200,
    top_sedentaires: int = 50,
) -> list[dict]:
    return _run(
        """
        WITH active_bikes AS (
            SELECT bike_name
            FROM staging_velib.stg_bikes
            GROUP BY bike_name
            HAVING
                COUNT(*) > 100
                AND max(ingested_at) >= now() - toIntervalHour(24)
        ),

        bike_stats AS (
            SELECT
                cs.bike_name,
                cs.latitude,
                cs.longitude,
                cs.station_name,
                cs.bike_electric,
                h.total_trips,
                h.health_score
            FROM analytics_velib.app_bike_current_state AS cs
            INNER JOIN mart_velib.agg_bike_health_ranking AS h
                USING (bike_name)
            INNER JOIN active_bikes
                USING (bike_name)
            WHERE cs.bike_block_cause IS NULL
        ),

        voyageurs AS (
            SELECT * FROM bike_stats
            ORDER BY total_trips DESC
            LIMIT {top_voyageurs:Int32}
        ),

        sedentaires AS (
            SELECT * FROM bike_stats
            ORDER BY total_trips ASC
            LIMIT {top_sedentaires:Int32}
        ),

        paired AS (
            SELECT
                s.bike_name AS sedentaire,
                s.total_trips AS sedentaire_trips,
                s.health_score AS sedentaire_health,
                s.station_name AS sedentaire_station,
                s.latitude AS sedentaire_lat,
                s.longitude AS sedentaire_lon,
                v.bike_name AS voyageur,
                v.total_trips AS voyageur_trips,
                v.health_score AS voyageur_health,
                v.station_name AS voyageur_station,
                v.latitude AS voyageur_lat,
                v.longitude AS voyageur_lon,
                geoDistance(
                    toFloat64(v.longitude),
                    toFloat64(v.latitude),
                    toFloat64(s.longitude),
                    toFloat64(s.latitude)
                ) AS distance_m,
                ROW_NUMBER() OVER (
                    PARTITION BY s.bike_name
                    ORDER BY
                        geoDistance(
                            toFloat64(v.longitude),
                            toFloat64(v.latitude),
                            toFloat64(s.longitude),
                            toFloat64(s.latitude)
                        ) ASC,
                        v.total_trips DESC
                ) AS rn
            FROM sedentaires AS s
            CROSS JOIN voyageurs AS v
        )

        SELECT
            sedentaire,
            sedentaire_trips,
            sedentaire_health,
            sedentaire_station,
            sedentaire_lat,
            sedentaire_lon,
            voyageur,
            voyageur_trips,
            voyageur_health,
            voyageur_station,
            voyageur_lat,
            voyageur_lon,
            distance_m
        FROM paired
        WHERE rn = 1
        ORDER BY sedentaire_trips ASC
        """,
        {
            "top_voyageurs": top_voyageurs,
            "top_sedentaires": top_sedentaires,
        },
    )
