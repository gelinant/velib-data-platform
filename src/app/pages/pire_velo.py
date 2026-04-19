import pandas as pd
import streamlit as st
from src.app.queries import block_causes, fleet_health, worst_bikes

st.header("Les pires vélos du parc")
st.caption(
    "Score de santé composite : batterie, notation, retours même station, "
    "inactivité, blocage. Les pires sont quasi tous électriques."
)

fleet = fleet_health()
if fleet:
    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        c1.metric("Flotte totale", f"{fleet['total_fleet']:,}")
        c2.metric(
            "Bloqués",
            f"{fleet['blocked']:,}",
            delta=f"{fleet['pct_blocked']} %",
            delta_color="inverse",
        )
        c3.metric(
            "Électriques bloqués",
            f"{fleet['electric_blocked']:,}",
            delta=f"/ {fleet['electric_total']:,}",
            delta_color="off",
        )

causes = block_causes()
if causes:
    with st.container(border=True):
        st.subheader("Pourquoi sont-ils bloqués ?")
        df_c = pd.DataFrame(causes)
        c1, c2 = st.columns([1, 2])
        with c1:
            st.dataframe(
                df_c,
                hide_index=True,
                use_container_width=True,
                column_config={
                    "bike_block_cause": "Cause",
                    "bikes": "Vélos",
                    "pct": "%",
                },
            )
        with c2:
            st.bar_chart(df_c, x="bike_block_cause", y="bikes")

limit = st.slider("Nombre de vélos", min_value=5, max_value=50, value=20)
data = worst_bikes(limit=limit)

if not data:
    st.warning("Aucune donnée disponible.")
    st.stop()

df = pd.DataFrame(data)

with st.container(border=True):
    st.subheader("Classement")
    st.dataframe(
        df[
            [
                "unhealthy_rank",
                "bike_name",
                "health_score",
                "total_trips",
                "battery_score",
                "rating_score",
                "same_station_score",
                "idle_score",
                "block_score",
                "bike_block_cause",
                "station_name",
            ]
        ],
        hide_index=True,
        use_container_width=True,
        column_config={
            "unhealthy_rank": st.column_config.NumberColumn("#"),
            "bike_name": "Vélo",
            "health_score": st.column_config.ProgressColumn(
                "Score", min_value=0, max_value=1, format="%.2f"
            ),
            "total_trips": "Trajets",
            "battery_score": st.column_config.ProgressColumn(
                "Batterie",
                min_value=0,
                max_value=1,
                format="%.2f",
            ),
            "rating_score": st.column_config.ProgressColumn(
                "Note",
                min_value=0,
                max_value=1,
                format="%.2f",
            ),
            "same_station_score": st.column_config.ProgressColumn(
                "Même stn",
                min_value=0,
                max_value=1,
                format="%.2f",
            ),
            "idle_score": st.column_config.ProgressColumn(
                "Inactif",
                min_value=0,
                max_value=1,
                format="%.2f",
            ),
            "block_score": st.column_config.ProgressColumn(
                "Bloqué",
                min_value=0,
                max_value=1,
                format="%.2f",
            ),
            "bike_block_cause": "Cause",
            "station_name": "Station",
        },
    )

with st.container(border=True):
    st.subheader("Décomposition du score")
    bike_ranks = dict(zip(df["bike_name"], df["unhealthy_rank"]))
    selected = st.selectbox(
        "Vélo",
        df["bike_name"].tolist(),
        format_func=lambda x: f"{x} (#{bike_ranks[x]})",
    )
    s = df[df["bike_name"] == selected].iloc[0]
    for key, label in [
        ("health_score", "Score global"),
        ("battery_score", "Batterie"),
        ("rating_score", "Notation"),
        ("same_station_score", "Retours même station"),
        ("idle_score", "Inactivité"),
        ("block_score", "Blocage"),
    ]:
        val = float(s[key] or 0)
        st.progress(val, text=f"{label}: {val:.2f}")

with st.container(border=True):
    st.subheader("Où sont les pires vélos ?")
    map_df = df.dropna(subset=["latitude", "longitude"])
    if not map_df.empty:
        st.map(map_df, latitude="latitude", longitude="longitude")
    else:
        st.info("Aucune position connue.")
