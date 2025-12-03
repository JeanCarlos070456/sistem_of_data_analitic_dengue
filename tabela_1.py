# tabela_1.py
import io
import math

import pandas as pd
import streamlit as st

from data_sinan import load_sinan


def _faixa_etaria(serie_idade):
    """Cria faixas etárias clássicas a partir de NU_IDADE_N."""
    bins = [0, 5, 10, 20, 30, 40, 50, 60, 70, 80, math.inf]
    labels = [
        "0–4", "5–9", "10–19", "20–29", "30–39",
        "40–49", "50–59", "60–69", "70–79", "80+",
    ]
    return pd.cut(serie_idade, bins=bins, labels=labels, right=False)


def _add_bloco_freq(
    linhas,
    df,
    col,
    rotulo_bloco,
    mapa=None,
    casos=None,
    obitos=None,
    derivado=False,
):
    """
    Adiciona linhas de frequência (n, %) ao bloco da Tabela 1.
    - df: DataFrame filtrado (casos)
    - col: nome da coluna (ou nome derivado, ex: 'faixa_idade')
    - rotulo_bloco: ex. 'Sexo', 'Raça/cor'
    - mapa: dicionário código -> rótulo amigável
    - casos / obitos: dataframes já filtrados
    """

    if col not in df.columns:
        return

    # cabeçalho do bloco (contagens como NA para não misturar tipos)
    linhas.append({
        "Variável": rotulo_bloco,
        "Casos n": pd.NA,
        "Casos %": "",
        "Óbitos n": pd.NA,
        "Óbitos %": "",
        "Total n": pd.NA,
        "Total %": "",
    })

    total_casos = len(casos)
    total_obitos = len(obitos)
    total_geral = len(df)

    serie_casos = casos[col]
    serie_obitos = obitos[col]
    serie_total = df[col]

    if mapa:
        categorias = [
            c for c in mapa.keys()
            if c in serie_total.dropna().unique().tolist()
        ]
    else:
        categorias = sorted(serie_total.dropna().unique(), key=str)

    for cat in categorias:
        label = mapa.get(cat, str(cat)) if mapa else str(cat)

        n_casos = int((serie_casos == cat).sum())
        n_obitos = int((serie_obitos == cat).sum())
        n_total = int((serie_total == cat).sum())

        linhas.append({
            "Variável": f"  {label}",
            "Casos n": n_casos,
            "Casos %": f"{(n_casos / total_casos * 100):.1f}" if total_casos else "",
            "Óbitos n": n_obitos,
            "Óbitos %": f"{(n_obitos / total_obitos * 100):.1f}" if total_obitos else "",
            "Total n": n_total,
            "Total %": f"{(n_total / total_geral * 100):.1f}" if total_geral else "",
        })


def montar_tabela1(df: pd.DataFrame) -> pd.DataFrame:
    """
    Monta uma Tabela 1 com:
    - Sexo (CS_SEXO)
    - Raça/cor (CS_RACA)
    - Faixa etária (NU_IDADE_N)
    - Escolaridade (CS_ESCOL_N), se existir
    - Local de residência (ZONA), se existir
    """
    if df.empty:
        return pd.DataFrame()

    casos = df.copy()

    # óbitos por dengue: EVOLUCAO == 2 (ajuste se necessário)
    if "EVOLUCAO" in df.columns:
        obitos = df[df["EVOLUCAO"] == 2].copy()
    else:
        obitos = df.iloc[0:0].copy()

    linhas: list[dict] = []

    # Sexo
    if "CS_SEXO" in df.columns:
        mapa_sexo = {
            "M": "Masculino",
            "F": "Feminino",
            "I": "Ignorado",
        }
        _add_bloco_freq(
            linhas,
            df,
            col="CS_SEXO",
            rotulo_bloco="Sexo",
            mapa=mapa_sexo,
            casos=casos,
            obitos=obitos,
        )

    # Raça/cor
    if "CS_RACA" in df.columns:
        mapa_raca = {
            1: "Branca",
            2: "Preta",
            3: "Amarela",
            4: "Parda",
            5: "Indígena",
            9: "Ignorado",
        }
        _add_bloco_freq(
            linhas,
            df,
            col="CS_RACA",
            rotulo_bloco="Raça/cor",
            mapa=mapa_raca,
            casos=casos,
            obitos=obitos,
        )

    # Faixa etária
    if "NU_IDADE_N" in df.columns:
        df_local = df.copy()
        casos_local = casos.copy()
        obitos_local = obitos.copy()

        df_local["faixa_idade"] = _faixa_etaria(df_local["NU_IDADE_N"])
        casos_local["faixa_idade"] = _faixa_etaria(casos_local["NU_IDADE_N"])
        obitos_local["faixa_idade"] = _faixa_etaria(obitos_local["NU_IDADE_N"])

        _add_bloco_freq(
            linhas,
            df_local,
            col="faixa_idade",
            rotulo_bloco="Faixa etária",
            mapa=None,
            casos=casos_local,
            obitos=obitos_local,
            derivado=True,
        )

    # Escolaridade
    if "CS_ESCOL_N" in df.columns:
        mapa_escol = {
            0: "Ignorado",
            1: "Analfabeto",
            2: "1ª a 4ª série incompleta",
            3: "4ª série completa",
            4: "5ª a 8ª série incompleta",
            5: "Ensino fundamental completo",
            6: "Ensino médio incompleto",
            7: "Ensino médio completo",
            8: "Superior incompleto",
            9: "Superior completo",
        }
        _add_bloco_freq(
            linhas,
            df,
            col="CS_ESCOL_N",
            rotulo_bloco="Escolaridade",
            mapa=mapa_escol,
            casos=casos,
            obitos=obitos,
        )

    # Zona
    if "ZONA" in df.columns:
        mapa_zona = {
            1: "Urbana",
            2: "Rural",
            3: "Periurbana",
            9: "Ignorado",
        }
        _add_bloco_freq(
            linhas,
            df,
            col="ZONA",
            rotulo_bloco="Local de residência",
            mapa=mapa_zona,
            casos=casos,
            obitos=obitos,
        )

    tabela = pd.DataFrame(linhas)
    return tabela


def render_tabela1_page(anos_sel: list[int] | None):
    """
    Renderiza a página 'Tabela 1' no Streamlit.
    """
    df = load_sinan(anos_sel)

    if df.empty:
        st.warning("Nenhum registro encontrado para UF 53 (DF) com os anos selecionados.")
        return

    total_casos = len(df)
    if "EVOLUCAO" in df.columns:
        total_obitos = int((df["EVOLUCAO"] == 2).sum())
    else:
        total_obitos = 0
    total_geral = total_casos

    st.subheader("Tabela 1 – Características dos casos de dengue (residentes no DF)")
    st.markdown(
        f"**Casos (n = {total_casos})**, "
        f"**Óbitos por dengue (n = {total_obitos})**, "
        f"**Total (n = {total_geral})**"
    )

    tabela1 = montar_tabela1(df)

    # versão amigável pro Streamlit/Arrow: colunas de contagem como string
    tabela1_display = tabela1.copy()
    for col in ["Casos n", "Óbitos n", "Total n"]:
        if col in tabela1_display.columns:
            tabela1_display[col] = tabela1_display[col].astype("string")

    st.dataframe(
        tabela1_display,
        width="stretch",
        height=700,
    )

    # Excel com a tabela "crua"
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        tabela1.to_excel(writer, index=False, sheet_name="Tabela1")
    buf.seek(0)

    st.download_button(
        "Baixar Tabela 1 em Excel",
        data=buf,
        file_name="tabela1_dengue_DF.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
