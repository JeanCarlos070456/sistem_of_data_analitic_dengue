# sidebar.py
from pathlib import Path

import pandas as pd
import streamlit as st

PROCESSED_FILE = Path("processed") / "sinan_dengue_DF_2019_2024.parquet"


@st.cache_data
def listar_anos():
    """
    Lê o Parquet consolidado e descobre os anos disponíveis.
    Se não achar o arquivo, devolve a lista padrão 2019–2024.
    """
    if PROCESSED_FILE.exists():
        df = pd.read_parquet(PROCESSED_FILE, columns=["ano"])
        anos = (
            df["ano"]
            .dropna()
            .astype(int)
            .drop_duplicates()
            .sort_values()
            .tolist()
        )
        return anos

    # fallback se o Parquet ainda não existir
    return [2019, 2020, 2021, 2022, 2023, 2024]


def build_sidebar():
    st.sidebar.title("Navegação")

    page = st.sidebar.radio(
    "Página",
    [
        "Tabela 1 – Descrição",
        "Tabela 2 – Análise bivariada",
        "Tabela 3 - Fatores ajustados",   
        "Tabela de dados (SINAN)",
        "Curvas epidêmicas",
    ],
)


    st.sidebar.markdown("---")
    st.sidebar.header("Filtros")

    anos_disponiveis = listar_anos()
    anos_sel = st.sidebar.multiselect(
        "Anos (ano do atendimento / notificação)",
        options=anos_disponiveis,
        default=anos_disponiveis,
    )

    st.sidebar.markdown("---")
    st.sidebar.write("UF de residência **fixa**: DF (53)")
    st.sidebar.write("Fonte: SINAN Dengue, 2019–2024")
    st.sidebar.write("Trabalho de Conclusão de Curso Layane")

    return page, anos_sel

