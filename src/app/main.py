import streamlit as st

st.set_page_config(
    page_title="Velib Data Platform",
    page_icon="🚲",
    layout="wide",
)

pg = st.navigation(
    [
        st.Page(
            "pages/accueil.py",
            title="Accueil",
            icon="📊",
            default=True,
        ),
        st.Page(
            "pages/pire_velo.py",
            title="Pire vélo du moment",
            icon="🚨",
        ),
        st.Page(
            "pages/stations.py",
            title="Stations",
            icon="📍",
        ),
        st.Page(
            "pages/voyageur_sedentaire.py",
            title="Voyageur vs Sédentaire",
            icon="🚲",
        ),
    ]
)
pg.run()
