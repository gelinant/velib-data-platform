import pandas as pd
import streamlit as st
from src.app.queries import (
    bike_of_the_day,
    daily_kpis,
    fleet_health,
    hourly_pattern,
    latest_kpi,
)

st.header("Velib Data Platform")
st.caption(
    "Analyse en temps réel du réseau Vélib' Métropole "
    "— données ouvertes GBFS, rafraîchies toutes les 5 minutes."
)

kpi = latest_kpi()
fleet = fleet_health()

if kpi is None or fleet is None:
    st.warning("Aucune donnée disponible.")
    st.stop()

with st.container(border=True):
    st.subheader("Aujourd'hui en un coup d'œil")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Vrais trajets", f"{kpi['real_trips']:,}")
    c2.metric("Vélos actifs", f"{kpi['active_bikes']:,}")
    c3.metric(
        "Flotte bloquée",
        f"{fleet['pct_blocked']} %",
        delta=f"{fleet['blocked']:,} vélos",
        delta_color="inverse",
    )
    c4.metric(
        "Passages atelier",
        kpi["workshop_visits_count"],
        help=(
            "Un passage atelier est détecté après 36 h d'absence. "
            "Les 3 derniers jours sont donc incomplets."
        ),
    )

with st.container(border=True):
    st.subheader(
        f"{kpi['dock_shuffle_ratio']:.0%} des mouvements ne sont pas de vrais trajets"
    )
    col_text, col_num = st.columns([3, 1])
    with col_text:
        st.markdown(
            f"Sur **{kpi['total_movements']:,}** mouvements détectés, "
            f"**{kpi['dock_shuffles']:,}** sont des changements de dock "
            "ou des allers-retours à la même station. "
            "Seuls les trajets entre deux stations différentes comptent."
        )
    with col_num:
        st.metric(
            "Brassage dock",
            f"{kpi['dock_shuffles']:,}",
            delta=f"{kpi['dock_shuffle_ratio']:.1%}",
            delta_color="inverse",
        )

star = bike_of_the_day()
if star:
    with st.container(border=True):
        st.subheader("Vélo voyageur d'hier")
        b1, b2, b3 = st.columns(3)
        b1.metric("Vélo", star["bike_name"])
        b2.metric(
            "Distance",
            f"{star['total_distance_m'] / 1000:.1f} km",
        )
        b3.metric("Trajets", star["trip_count"])
        if star.get("station_name"):
            st.caption(
                f"Actuellement à **{star['station_name']}** "
                f"— {star['total_hours']}h de route."
            )

with st.container(border=True):
    st.subheader("Le brassage nocturne")
    st.markdown(
        "La nuit, plus de **90 %** des mouvements détectés sont du "
        "brassage de dock — pas des trajets réels. "
        "Le matin (5h–9h) et le soir (17h–20h), "
        "le ratio tombe sous 10 %."
    )

    hourly = hourly_pattern()
    if hourly:
        df_h = pd.DataFrame(hourly)
        tab1, tab2, tab3 = st.tabs(
            ["Vrais trajets", "% brassage dock", "Durée moyenne"]
        )
        with tab1:
            st.bar_chart(df_h, x="hour", y="real_trips")
        with tab2:
            st.bar_chart(df_h, x="hour", y="pct_dock_shuffle")
        with tab3:
            st.line_chart(df_h, x="hour", y="avg_trip_min")

with st.container(border=True):
    st.subheader("Tendances sur 30 jours")

    history = daily_kpis(days=30)
    if history:
        df = pd.DataFrame(history)
        df["metric_date"] = pd.to_datetime(df["metric_date"])
        df = df.sort_values("metric_date")

        tab1, tab2, tab3 = st.tabs(
            ["Vrais trajets", "Ratio brassage", "Passages atelier"]
        )
        with tab1:
            st.line_chart(df, x="metric_date", y="real_trips")
        with tab2:
            st.line_chart(df, x="metric_date", y="dock_shuffle_ratio")
        with tab3:
            st.line_chart(df, x="metric_date", y="workshop_visits_count")
            st.caption(
                "Les 3 derniers jours sont incomplets "
                "(les passages atelier ne sont confirmés "
                "qu'après 36 h d'absence)."
            )
    else:
        st.info("Pas encore assez d'historique.")

st.divider()
st.caption(
    "Données issues de l'opendata GBFS Vélib' Métropole. "
    "Analyse non-affiliée à Vélib' Métropole, "
    "Smovengo ou la Ville de Paris."
)
