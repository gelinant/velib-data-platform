import pandas as pd
import streamlit as st
from src.app.queries import top_stations_stable, top_stations_volatile

st.header("Stations : les plus prévisibles et les plus chaotiques")
st.caption(
    "Classement par écart-type du taux de remplissage sur 90 jours. "
    "Une station volatile vide et remplit de façon imprévisible."
)

limit = st.slider("Top N", min_value=5, max_value=30, value=10)

STATION_COLUMNS = [
    "station_name",
    "avg_fill",
    "stddev",
    "pct_empty",
    "pct_full",
]

STATION_CONFIG = {
    "station_name": "Station",
    "avg_fill": st.column_config.ProgressColumn(
        "Remplissage moyen",
        min_value=0,
        max_value=1,
        format="%.3f",
    ),
    "stddev": "Écart-type",
    "pct_empty": "% vide",
    "pct_full": "% plein",
}

col1, col2 = st.columns(2)

with col1:
    with st.container(border=True):
        st.subheader("Les plus imprévisibles")
        volatile = top_stations_volatile(limit=limit)
        if volatile:
            df_v = pd.DataFrame(volatile)
            st.dataframe(
                df_v[STATION_COLUMNS],
                hide_index=True,
                use_container_width=True,
                column_config=STATION_CONFIG,
            )
            st.map(
                df_v,
                latitude="latitude",
                longitude="longitude",
                color="#ff4b4b",
            )
        else:
            st.info("Aucune donnée.")

with col2:
    with st.container(border=True):
        st.subheader("Les plus stables")
        stable = top_stations_stable(limit=limit)
        if stable:
            df_s = pd.DataFrame(stable)
            st.dataframe(
                df_s[STATION_COLUMNS],
                hide_index=True,
                use_container_width=True,
                column_config=STATION_CONFIG,
            )
            st.map(
                df_s,
                latitude="latitude",
                longitude="longitude",
                color="#29b09d",
            )
        else:
            st.info("Aucune donnée.")
