import pandas as pd
import streamlit as st
from src.app.queries import voyageur_sedentaire

st.header("Voyageur vs Sédentaire")
st.caption(
    "Pour chaque vélo sédentaire (peu de trajets), on trouve "
    "le voyageur le plus proche géographiquement. "
    "Vélos bloqués et récemment mis en service exclus."
)

data = voyageur_sedentaire()

if not data:
    st.warning("Aucune donnée disponible.")
    st.stop()

df = pd.DataFrame(data)

with st.container(border=True):
    c1, c2, c3 = st.columns(3)
    c1.metric("Paires", len(df))
    c2.metric(
        "Distance moyenne",
        f"{df['distance_m'].mean():,.0f} m",
    )
    ratio = df["voyageur_trips"].mean() / max(df["sedentaire_trips"].mean(), 1)
    c3.metric(
        "Ratio trajets",
        f"×{ratio:.0f}",
        help="Trajets moyens voyageur / sédentaire",
    )

with st.container(border=True):
    st.subheader("Paires")
    st.dataframe(
        df[
            [
                "sedentaire",
                "sedentaire_trips",
                "sedentaire_station",
                "voyageur",
                "voyageur_trips",
                "voyageur_station",
                "distance_m",
            ]
        ],
        hide_index=True,
        use_container_width=True,
        column_config={
            "sedentaire": "Sédentaire",
            "sedentaire_trips": st.column_config.NumberColumn("Trajets", format="%d"),
            "sedentaire_station": "Station",
            "voyageur": "Voyageur",
            "voyageur_trips": st.column_config.NumberColumn("Trajets", format="%d"),
            "voyageur_station": "Station",
            "distance_m": st.column_config.NumberColumn("Distance", format="%.0f m"),
        },
    )

with st.container(border=True):
    st.subheader("Carte")
    sed = df[["sedentaire_lat", "sedentaire_lon"]].rename(
        columns={"sedentaire_lat": "lat", "sedentaire_lon": "lon"}
    )
    sed["type"] = "Sédentaire"

    voy = df[["voyageur_lat", "voyageur_lon"]].rename(
        columns={"voyageur_lat": "lat", "voyageur_lon": "lon"}
    )
    voy["type"] = "Voyageur"

    points = pd.concat([sed, voy]).dropna(subset=["lat", "lon"])

    if not points.empty:
        st.map(points, latitude="lat", longitude="lon")
    else:
        st.info("Aucune position connue.")
