# data_sinan.py
from pathlib import Path
import io

import pandas as pd
import streamlit as st

# Arquivo parquet consolidado (DF, 2019–2024), gerado pelo preprocess_sinan.py
PROCESSED_FILE = Path("processed") / "sinan_dengue_DF_2019_2024.parquet"


@st.cache_data
def load_sinan(anos=None):
    """
    Lê o arquivo Parquet consolidado (residentes no DF – UF 53)
    e filtra pelos anos selecionados, se fornecidos.
    """
    if not PROCESSED_FILE.exists():
        raise FileNotFoundError(
            f"Arquivo processado não encontrado: {PROCESSED_FILE}. "
            "Rode primeiro o script preprocess_sinan.py."
        )

    df = pd.read_parquet(PROCESSED_FILE)

    if anos:
        anos_set = set(anos)
        if "ano" in df.columns:
            df = df[df["ano"].isin(anos_set)]

    return df


def render_data_sinan_page(anos_sel):
    """
    Página 'Tabela de dados': mostra todas as colunas do banco filtrado
    para DF e anos selecionados, permitindo escolher colunas e baixar.
    """
    df = load_sinan(anos_sel)

    if df.empty:
        st.warning("Nenhum registro encontrado para UF 53 (DF) com os anos selecionados.")
        return

    st.subheader("Tabela de dados – Dengue SINAN (residentes no DF – UF 53)")

    st.markdown(
        f"- Linhas: **{len(df):,}**  \n"
        f"- Colunas: **{df.shape[1]}**"
    )

    st.markdown("#### Seleção de colunas")

    colunas = list(df.columns)
    colunas_sel = st.multiselect(
        "Escolha as colunas para exibir:",
        options=colunas,
        default=colunas,  # se ficar pesado, depois a gente limita
    )

    if not colunas_sel:
        st.info("Selecione pelo menos uma coluna para visualizar a tabela.")
        return

    st.markdown("#### Visualização dos dados (anos filtrados, DF)")
    st.dataframe(
        df[colunas_sel],
        width="stretch",
        height=700,
    )

    # --- downloads ---
    anos_str = (
        "todos"
        if not anos_sel
        else "_".join(str(a) for a in sorted(anos_sel))
    )

    # CSV
    csv_bytes = df[colunas_sel].to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "Baixar CSV (anos filtrados, DF, colunas selecionadas)",
        data=csv_bytes,
        file_name=f"dados_dengue_DF_{anos_str}.csv",
        mime="text/csv",
    )

    # Excel
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df[colunas_sel].to_excel(writer, index=False, sheet_name="dados_DF")
    buf.seek(0)

    st.download_button(
        "Baixar Excel (anos filtrados, DF, colunas selecionadas)",
        data=buf,
        file_name=f"dados_dengue_DF_{anos_str}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
