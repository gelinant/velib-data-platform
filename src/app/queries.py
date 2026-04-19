import os

import streamlit as st
from google.cloud import bigquery

PROJECT = os.environ.get("GCP_PROJECT", "")


@st.cache_resource
def get_client() -> bigquery.Client:
    return bigquery.Client(project=PROJECT)


def _run(sql: str, params: list | None = None) -> list[dict]:
    job_config = bigquery.QueryJobConfig(query_parameters=params or [])
    rows = get_client().query(sql, job_config=job_config).result()
    return [dict(row) for row in rows]


@st.cache_data(ttl=300)
def daily_kpis(days: int = 30) -> list[dict]:
    return _run(
        """
        SELECT *
        FROM `analytics_velib.app_daily_kpis`
        WHERE metric_date >= TIMESTAMP_SUB(
            CURRENT_TIMESTAMP(), INTERVAL @days DAY
        )
        ORDER BY metric_date DESC
        """,
        [bigquery.ScalarQueryParameter("days", "INT64", days)],
    )


@st.cache_data(ttl=300)
def latest_kpi() -> dict | None:
    rows = _run("""
        SELECT *
        FROM `analytics_velib.app_daily_kpis`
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
        FROM `mart_velib.agg_bike_health_ranking` AS h
        LEFT JOIN `analytics_velib.app_bike_current_state` AS cs
            USING (bike_name)
        ORDER BY h.unhealthy_rank ASC
        LIMIT @limit
        """,
        [bigquery.ScalarQueryParameter("limit", "INT64", limit)],
    )


@st.cache_data(ttl=300)
def fleet_health() -> dict | None:
    rows = _run("""
        SELECT
            COUNT(*) AS total_fleet,
            COUNTIF(bike_block_cause IS NOT NULL) AS blocked,
            COUNTIF(bike_block_cause IS NULL) AS available,
            ROUND(
                COUNTIF(bike_block_cause IS NOT NULL)
                / COUNT(*) * 100, 1
            ) AS pct_blocked,
            COUNTIF(bike_electric) AS electric_total,
            COUNTIF(
                bike_electric AND bike_block_cause IS NOT NULL
            ) AS electric_blocked
        FROM `analytics_velib.app_bike_current_state`
    """)
    return rows[0] if rows else None


@st.cache_data(ttl=300)
def block_causes() -> list[dict]:
    return _run("""
        SELECT
            bike_block_cause,
            COUNT(*) AS bikes,
            ROUND(COUNT(*) / SUM(COUNT(*)) OVER() * 100, 1) AS pct
        FROM `analytics_velib.app_bike_current_state`
        WHERE bike_block_cause IS NOT NULL
        GROUP BY bike_block_cause
        ORDER BY bikes DESC
    """)


@st.cache_data(ttl=300)
def hourly_pattern() -> list[dict]:
    return _run("""
        SELECT
            EXTRACT(HOUR FROM departure_ts) AS hour,
            COUNT(*) AS movements,
            COUNTIF(NOT is_same_station) AS real_trips,
            ROUND(
                COUNTIF(is_dock_shuffle) / COUNT(*) * 100, 1
            ) AS pct_dock_shuffle,
            ROUND(AVG(
                IF(NOT is_same_station, duration_s / 60.0, NULL)
            ), 1) AS avg_trip_min,
            ROUND(AVG(
                IF(NOT is_same_station, distance_m, NULL)
            ), 0) AS avg_distance_m
        FROM `mart_velib.fct_trips`
        WHERE departure_ts >= TIMESTAMP_SUB(
            CURRENT_TIMESTAMP(), INTERVAL 7 DAY
        )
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
            ROUND(v.avg_fill_ratio, 3) AS avg_fill,
            ROUND(v.stddev_fill_ratio, 3) AS stddev,
            ROUND(v.pct_empty * 100, 1) AS pct_empty,
            ROUND(v.pct_full * 100, 1) AS pct_full,
            s.latitude,
            s.longitude
        FROM `analytics_velib.app_station_volatility` AS v
        JOIN `staging_velib.stg_stations` AS s USING (station_id)
        ORDER BY v.volatility_rank ASC
        LIMIT @limit
        """,
        [bigquery.ScalarQueryParameter("limit", "INT64", limit)],
    )


@st.cache_data(ttl=300)
def top_stations_stable(limit: int = 10) -> list[dict]:
    return _run(
        """
        SELECT
            v.station_id,
            s.station_name,
            ROUND(v.avg_fill_ratio, 3) AS avg_fill,
            ROUND(v.stddev_fill_ratio, 3) AS stddev,
            ROUND(v.pct_empty * 100, 1) AS pct_empty,
            ROUND(v.pct_full * 100, 1) AS pct_full,
            s.latitude,
            s.longitude
        FROM `analytics_velib.app_station_volatility` AS v
        JOIN `staging_velib.stg_stations` AS s USING (station_id)
        ORDER BY v.stability_rank ASC
        LIMIT @limit
        """,
        [bigquery.ScalarQueryParameter("limit", "INT64", limit)],
    )


@st.cache_data(ttl=300)
def bike_of_the_day() -> dict | None:
    rows = _run("""
        SELECT
            b.bike_name,
            b.trip_count,
            ROUND(b.total_distance_m) AS total_distance_m,
            ROUND(b.total_duration_s / 3600, 1) AS total_hours,
            b.is_electric,
            cs.station_name,
            cs.latitude,
            cs.longitude
        FROM `analytics_velib.app_bike_daily_summary` AS b
        LEFT JOIN `analytics_velib.app_bike_current_state` AS cs
            USING (bike_name)
        WHERE b.trip_date = TIMESTAMP(CURRENT_DATE() - 1)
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
            FROM `staging_velib.stg_bikes`
            GROUP BY bike_name
            HAVING
                COUNT(*) > 100
                AND MAX(ingested_at) >= TIMESTAMP_SUB(
                    CURRENT_TIMESTAMP(), INTERVAL 24 HOUR
                )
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
            FROM `analytics_velib.app_bike_current_state` AS cs
            INNER JOIN `mart_velib.agg_bike_health_ranking` AS h
                USING (bike_name)
            INNER JOIN active_bikes
                USING (bike_name)
            WHERE cs.bike_block_cause IS NULL
        ),

        voyageurs AS (
            SELECT * FROM bike_stats
            ORDER BY total_trips DESC
            LIMIT @top_voyageurs
        ),

        sedentaires AS (
            SELECT * FROM bike_stats
            ORDER BY total_trips ASC
            LIMIT @top_sedentaires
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
                ST_DISTANCE(
                    ST_GEOGPOINT(v.longitude, v.latitude),
                    ST_GEOGPOINT(s.longitude, s.latitude)
                ) AS distance_m,
                ROW_NUMBER() OVER (
                    PARTITION BY s.bike_name
                    ORDER BY
                        ST_DISTANCE(
                            ST_GEOGPOINT(v.longitude, v.latitude),
                            ST_GEOGPOINT(s.longitude, s.latitude)
                        ) ASC,
                        v.total_trips DESC
                ) AS rn
            FROM sedentaires AS s
            CROSS JOIN voyageurs AS v
        )

        SELECT * EXCEPT (rn)
        FROM paired
        WHERE rn = 1
        ORDER BY sedentaire_trips ASC
        """,
        [
            bigquery.ScalarQueryParameter("top_voyageurs", "INT64", top_voyageurs),
            bigquery.ScalarQueryParameter("top_sedentaires", "INT64", top_sedentaires),
        ],
    )
