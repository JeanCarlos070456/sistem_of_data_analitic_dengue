# tabela.py

import os
import streamlit as st
import pandas as pd
from dbfread import DBF


# =========================
# CONFIG: caminhos das bases
# =========================

INFOSAUDE_DIR = "data-INFOSAUDE"  # pasta com CSV(s) do InfoSaúde
SINAN_DIR = "data-SINAN"          # pasta com DBF(s) do SINAN

# possíveis nomes de coluna de escolaridade em diferentes bases
ESCOLARIDADE_CANDIDATOS = [
    "escolaridade",
    "escolaridade_resumida",
    "grau_instrucao",
    "ESCOLARIDADE",
]


# =========================
# CARGA DE DADOS
# =========================

@st.cache_data
def load_infosaude_from_dir(infosaude_dir):
    """
    Lê todos os CSVs da pasta data-INFOSAUDE e concatena.
    Assume separador ';' (padrão dos dados que você mandou).
    """
    frames = []

    for fname in os.listdir(infosaude_dir):
        if fname.lower().endswith(".csv"):
            path = os.path.join(infosaude_dir, fname)
            df = pd.read_csv(path, sep=";", engine="python")
            frames.append(df)

    if not frames:
        return pd.DataFrame()

    df_all = pd.concat(frames, ignore_index=True)
    return df_all


@st.cache_data
def load_sinan_from_dbf(sinan_dir):
    """
    Lê todos os arquivos .dbf do diretório do SINAN
    e concatena em um único DataFrame.
    """
    frames = []

    for fname in os.listdir(sinan_dir):
        if fname.lower().endswith(".dbf"):
            path = os.path.join(sinan_dir, fname)
            table = DBF(path, encoding="latin-1")  # ajuste encoding se der erro
            df_year = pd.DataFrame(iter(table))
            frames.append(df_year)

    if not frames:
        return pd.DataFrame()

    df_all = pd.concat(frames, ignore_index=True)

    # ====== MAPEAR NOMES DE COLUNA DO SINAN PARA O PADRÃO ======
    # Ajuste esse dicionário de acordo com os nomes reais das colunas do seu DBF.
    # Dica: rode no Python um print(df_all.columns) para ver.
    rename_map = {
        # "NU_ANO"     : "ano_prim_sintomas",
        # "SE_PRI"     : "ano_semana_prim_sintomas_svs",
        # "DT_PRST"    : "data_prim_sintomas",
        # "CLASSI_FIN" : "class_final",
        # "CLASSI_FIN" : "classificacao",
        # "ID_MN_RESI" : "radf_res",
        # "ID_REGIONA" : "regiao_saude_res",
        # "SG_UF"      : "uf_res",
        # "CS_SEXO"    : "sexo",
        # "CS_RACA"    : "raca_cor",
        # "ID_FAIXA"   : "i_faixa_etaria",
        # "EVOLUCAO"   : "evolucao",
        # "HOSPITAL"   : "hospitalizacao",
    }

    df_all = df_all.rename(columns=rename_map)

    return df_all


def load_infosaude():
    return load_infosaude_from_dir(INFOSAUDE_DIR)


def load_sinan():
    return load_sinan_from_dbf(SINAN_DIR)


def encontrar_col_escolaridade(df):
    for col in ESCOLARIDADE_CANDIDATOS:
        if col in df.columns:
            return col
    return None


# =========================
# LÓGICA EPIDEMIOLÓGICA BÁSICA
# =========================

def normalizar_evolucao(df):
    """
    Tenta padronizar a coluna 'evolucao' para texto.
    - InfoSaúde já vem em texto (Cura, Ign/Branco, etc.)
    - SINAN costuma vir codificado (1=cura, 2=óbito doença, 3=óbito outra causa, 9=ignorado)
    """
    if "evolucao" not in df.columns:
        return df

    df = df.copy()
    col = df["evolucao"]

    # Se for numérica ou só tiver dígitos, mapeia códigos
    if pd.api.types.is_numeric_dtype(col) or col.astype(str).str.fullmatch(r"\d+").all():
        mapa = {
            1: "Cura",
            2: "Óbito pelo agravo notificado",
            3: "Óbito por outras causas",
            9: "Ign/Branco",
        }
        # trata o caso em que veio como string de número
        df["evolucao"] = col.map(
            lambda x: mapa.get(int(x), None) if pd.notna(x) and str(x).isdigit() else None
        )
    else:
        # já é texto, só garante string
        df["evolucao"] = col.astype(str)

    return df


def add_flags_casos_obitos(df):
    """
    Define:
      - óbito: evolucao contém 'Óbito'
      - ignorado: evolucao em ['Ign/Branco', 'Não Informado', 'None', 'nan']
      - casos: registros que não são óbito nem ignorado
    """
    df = normalizar_evolucao(df)
    df = df.copy()

    evol = df.get("evolucao", pd.Series(index=df.index, dtype="object")).fillna("")

    is_obito = evol.str.contains("Óbito", case=False, na=False)
    is_ignorado = evol.isin(["Ign/Branco", "Não Informado", "None", "nan", ""])
    is_caso = (~is_obito) & (~is_ignorado)

    df["is_obito"] = is_obito
    df["is_caso"] = is_caso
    df["is_total"] = df["is_obito"] | df["is_caso"]

    return df


def resumo_por_variavel(df, col, nome_variavel):
    """
    Gera tabela:
    Variável | Categoria | Casos n | Casos % | Óbitos n | Óbitos % | Total n | Total %
    """
    if col not in df.columns:
        return pd.DataFrame()

    sub = df[df["is_total"]]

    if sub.empty:
        return pd.DataFrame()

    grupo = sub.groupby(col, dropna=False)

    casos_n = grupo["is_caso"].sum()
    obitos_n = grupo["is_obito"].sum()
    total_n = grupo["is_total"].sum()

    total_casos = casos_n.sum()
    total_obitos = obitos_n.sum()
    total_geral = total_n.sum()

    casos_pct = (casos_n / total_casos * 100).round(1) if total_casos > 0 else 0
    obitos_pct = (obitos_n / total_obitos * 100).round(1) if total_obitos > 0 else 0
    total_pct = (total_n / total_geral * 100).round(1) if total_geral > 0 else 0

    tabela = pd.DataFrame({
        "Variável": nome_variavel,
        "Categoria": casos_n.index.astype(str),
        "Casos (n)": casos_n.values,
        "Casos (%)": casos_pct.values,
        "Óbitos (n)": obitos_n.values,
        "Óbitos (%)": obitos_pct.values,
        "Total (n)": total_n.values,
        "Total (%)": total_pct.values,
    })

    return tabela


def aplicar_filtros(df,
                    ano_sel,
                    faixa_sel,
                    raca_sel,
                    escolaridade_col,
                    escolaridade_val):
    df_f = df.copy()

    if ano_sel and ano_sel != "Todos" and "ano_prim_sintomas" in df_f.columns:
        df_f = df_f[df_f["ano_prim_sintomas"] == ano_sel]

    if faixa_sel and faixa_sel != "Todos" and "i_faixa_etaria" in df_f.columns:
        df_f = df_f[df_f["i_faixa_etaria"] == faixa_sel]

    if raca_sel and raca_sel != "Todos" and "raca_cor" in df_f.columns:
        df_f = df_f[df_f["raca_cor"] == raca_sel]

    if escolaridade_col and escolaridade_val and escolaridade_val != "Todos":
        df_f = df_f[df_f[escolaridade_col] == escolaridade_val]

    return df_f


# =========================
# PÁGINA TABELA
# =========================

def render_tabela_page():
    st.header("Tabela de variáveis – Dengue (SINAN / InfoSaúde)")

    # Escolha da base
    base = st.sidebar.radio(
        "Base de dados",
        ("InfoSaúde", "SINAN"),
        help="Selecione qual base deseja analisar.",
    )

    if base == "InfoSaúde":
        df = load_infosaude()
    else:
        df = load_sinan()

    if df.empty:
        st.error("Base selecionada está vazia ou não foi carregada corretamente.")
        return

    df = add_flags_casos_obitos(df)
    escolaridade_col = encontrar_col_escolaridade(df)

    # -----------------
    # Filtros na sidebar
    # -----------------
    st.sidebar.subheader("Filtros")

    # Ano
    if "ano_prim_sintomas" in df.columns:
        anos = sorted(df["ano_prim_sintomas"].dropna().unique())
        ano_sel = st.sidebar.selectbox(
            "Ano (início dos sintomas)",
            ["Todos"] + list(anos),
        )
    else:
        ano_sel = None
        st.sidebar.info("Base sem coluna 'ano_prim_sintomas'.")

    # Faixa etária
    if "i_faixa_etaria" in df.columns:
        faixas = sorted(df["i_faixa_etaria"].dropna().unique())
        faixa_sel = st.sidebar.selectbox(
            "Faixa etária (anos)",
            ["Todos"] + list(faixas),
        )
    else:
        faixa_sel = None
        st.sidebar.info("Base sem coluna de faixa etária.")

    # Raça/cor
    if "raca_cor" in df.columns:
        racas = sorted(df["raca_cor"].dropna().unique())
        raca_sel = st.sidebar.selectbox(
            "Raça/cor",
            ["Todos"] + list(racas),
        )
    else:
        raca_sel = None
        st.sidebar.info("Base sem coluna 'raca_cor'.")

    # Escolaridade
    if escolaridade_col:
        esc_vals = sorted(df[escolaridade_col].dropna().unique())
        esc_sel = st.sidebar.selectbox(
            f"Escolaridade ({escolaridade_col})",
            ["Todos"] + list(esc_vals),
        )
    else:
        esc_sel = None
        st.sidebar.warning("Base sem informação de escolaridade identificada.")

    # aplica filtros
    df_filtrado = aplicar_filtros(
        df,
        ano_sel=ano_sel,
        faixa_sel=faixa_sel,
        raca_sel=raca_sel,
        escolaridade_col=escolaridade_col,
        escolaridade_val=esc_sel,
    )

    st.markdown(f"**Registros após filtros:** {len(df_filtrado)}")

    if df_filtrado.empty:
        st.warning("Nenhum registro encontrado com esses filtros.")
        return

    # -----------------
    # Tabelas resumo
    # -----------------
    tabelas = []

    if "sexo" in df_filtrado.columns:
        tabelas.append(resumo_por_variavel(df_filtrado, "sexo", "Sexo"))

    if "raca_cor" in df_filtrado.columns:
        tabelas.append(resumo_por_variavel(df_filtrado, "raca_cor", "Raça/cor"))

    if "i_faixa_etaria" in df_filtrado.columns:
        tabelas.append(resumo_por_variavel(df_filtrado, "i_faixa_etaria", "Faixa etária (anos)"))

    if not tabelas:
        st.error("Nenhuma das variáveis esperadas (sexo, raça/cor, faixa etária) está disponível.")
        return

    tabela_final = pd.concat(tabelas, ignore_index=True)

    st.subheader("Tabela 1 – Distribuição de casos e óbitos por variáveis selecionadas")
    st.dataframe(tabela_final, use_container_width=True)

    # botão de download
    csv_bytes = tabela_final.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "Baixar tabela em CSV",
        data=csv_bytes,
        file_name="tabela_dengue_resumo.csv",
        mime="text/csv",
    )
