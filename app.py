# app.py
import streamlit as st

from sidebar import build_sidebar
from tabela_1 import render_tabela1_page
from data_sinan import render_data_sinan_page
from curvas import render_curvas_page
from tabela_2 import render_tabela2_page
from tabela_3 import render_tabela3_page

st.set_page_config(page_title="Painel Dengue – DF (SINAN)", layout="wide")


def main():
    page, anos_sel = build_sidebar()

    if page == "Tabela 1 – Descrição":
        render_tabela1_page(anos_sel)
    elif page == "Tabela 2 – Análise bivariada":
        render_tabela2_page(anos_sel)
    elif page == "Tabela 3 - Fatores ajustados":
        render_tabela3_page(anos_sel)      
    elif page == "Tabela de dados (SINAN)":
        render_data_sinan_page(anos_sel)
    elif page == "Curvas epidêmicas":
        render_curvas_page(anos_sel)
    else:
        st.error("Página desconhecida.")


if __name__ == "__main__":
    main()
