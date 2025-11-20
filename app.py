# app.py
import streamlit as st
from tabela import render_tabela_page
from mapa_dengue import render_mapa_page

# Config geral da aplicação
st.set_page_config(
    page_title="Dengue – Tabelas e Mapas",
    layout="wide",
)
st.write("Trabalho de Conclusão de Curso- Layane")

st.title("Painéis analíticos – Dengue")

pagina = st.sidebar.radio(
    "Navegação",
    ("Tabela", "Mapa"),
)

if pagina == "Tabela":
    render_tabela_page()
elif pagina == "Mapa":
    render_mapa_page()
