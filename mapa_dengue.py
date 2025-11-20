# mapa_dengue.py
import streamlit as st
import folium
from folium.plugins import MarkerCluster
from streamlit_folium import st_folium

# =========================
# DADOS DE EXEMPLO
# Substitua pelas suas coordenadas reais
# =========================

# Cada item: (lat, lon, descrição)
OBITOS = [
    (-15.80, -47.90, "Óbito 1"),
    (-15.75, -47.95, "Óbito 2"),
]

CURAS = [
    (-15.82, -47.88, "Cura 1"),
    (-15.78, -47.92, "Cura 2"),
]

IGNORADOS = [
    (-15.79, -47.91, "Ignorado 1"),
]


def criar_mapa(mostrar_obitos: bool, mostrar_curas: bool, mostrar_ignorados: bool):
    # Centro aproximado do DF
    center_lat, center_lon = -15.80, -47.90
    m = folium.Map(location=[center_lat, center_lon], zoom_start=11, tiles="CartoDB positron")

    cluster = MarkerCluster().add_to(m)

    if mostrar_obitos:
        for lat, lon, desc in OBITOS:
            folium.CircleMarker(
                location=[lat, lon],
                radius=6,
                color="red",
                fill=True,
                fill_color="red",
                fill_opacity=0.9,
                popup=f"Óbito - {desc}",
            ).add_to(cluster)

    if mostrar_curas:
        for lat, lon, desc in CURAS:
            folium.CircleMarker(
                location=[lat, lon],
                radius=6,
                color="green",
                fill=True,
                fill_color="green",
                fill_opacity=0.9,
                popup=f"Cura - {desc}",
            ).add_to(cluster)

    if mostrar_ignorados:
        for lat, lon, desc in IGNORADOS:
            folium.CircleMarker(
                location=[lat, lon],
                radius=6,
                color="white",
                fill=True,
                fill_color="white",
                fill_opacity=0.9,
                popup=f"Ignorado - {desc}",
            ).add_to(cluster)

    return m


def render_mapa_page():
    st.header("Mapa de pontos – Evolução dos casos de dengue")

    st.sidebar.subheader("Camadas")
    mostrar_obitos = st.sidebar.checkbox("Óbitos", value=True)
    mostrar_curas = st.sidebar.checkbox("Curas", value=True)
    mostrar_ignorados = st.sidebar.checkbox("Ignorados", value=True)

    mapa = criar_mapa(mostrar_obitos, mostrar_curas, mostrar_ignorados)

    st_folium(mapa, width=900, height=600)
