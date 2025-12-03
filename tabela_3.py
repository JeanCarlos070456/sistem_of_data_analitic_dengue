# tabela_3.py
import io
import math

import pandas as pd
import streamlit as st
import statsmodels.formula.api as smf

from data_sinan import load_sinan


# ----------------- helpers estatísticos -----------------


def _calc_or_ci_p(beta: float, se: float):
    """
    Converte coeficiente logístico em OR, IC95% e p-valor (Wald).

    Se beta/se forem absurdos (muito grandes ou não finitos),
    retorna None para evitar OverflowError.
    """
    if se <= 0 or not math.isfinite(beta) or not math.isfinite(se):
        return None, None, None, None

    # coeficientes absurdos => modelo instável (separação completa, etc.)
    if abs(beta) > 50 or se > 50:
        return None, None, None, None

    try:
        or_ = math.exp(beta)
        lcl = math.exp(beta - 1.96 * se)
        ucl = math.exp(beta + 1.96 * se)
    except OverflowError:
        return None, None, None, None

    z = beta / se if se > 0 else 0.0
    p = 2.0 * (1.0 - 0.5 * math.erfc(-abs(z) / math.sqrt(2.0)))

    return or_, lcl, ucl, p


def _fmt_or_ic(or_, lcl, ucl):
    """Formata 'OR (IC95%)' em português, com vírgula."""
    if or_ is None or lcl is None or ucl is None:
        return ""
    txt = f"{or_:.2f} ({lcl:.2f}–{ucl:.2f})"
    return txt.replace(".", ",")


def _fmt_p(p):
    """Formata p-valor em português."""
    if p is None:
        return ""
    if p < 0.001:
        return "<0,001"
    return f"{p:.3f}".replace(".", ",")


def _extrair_or_por_variavel(result, var, categorias, ref_cat):
    """
    Lê os coeficientes do modelo logístico para uma variável categórica
    e devolve OR, IC95% e p-valor por categoria.
    """
    saida = {}

    for cat in categorias:
        # categoria de referência: OR = 1,00
        if cat == ref_cat:
            saida[cat] = {
                "or": 1.0,
                "lcl": None,
                "ucl": None,
                "p": None,
            }
            continue

        param_name = f"C({var})[T.{cat}]"
        if param_name not in result.params:
            # categoria ausente no modelo (sem dados suficientes)
            saida[cat] = {"or": None, "lcl": None, "ucl": None, "p": None}
            continue

        beta = float(result.params[param_name])
        se = float(result.bse[param_name])
        or_, lcl, ucl, p = _calc_or_ci_p(beta, se)

        saida[cat] = {"or": or_, "lcl": lcl, "ucl": ucl, "p": p}

    return saida


def _fit_logit_seguro(formula: str, data: pd.DataFrame):
    """
    Ajusta um modelo logístico e devolve (resultado, convergiu?, erro_str).

    Não levanta exceção pro Streamlit, só retorna o erro em texto.
    """
    try:
        res = smf.logit(formula, data=data).fit(disp=False, maxiter=200)
        convergiu = True
        if hasattr(res, "mle_retvals"):
            convergiu = bool(res.mle_retvals.get("converged", True))
        return res, convergiu, None
    except Exception as e:
        return None, False, str(e)


# ----------------- render da página -----------------


def render_tabela3_page(anos_sel):
    """
    Tabela 3 – Fatores de risco ajustados independentemente associados.

    - Desfecho: óbito por dengue (EVOLUCAO == 2).
    - Preditores: grupos etários e nível de escolaridade (agrupado).
    """
    df_raw = load_sinan(anos_sel)

    if df_raw.empty:
        st.warning("Nenhum registro encontrado para os anos selecionados (DF).")
        return

    # normaliza nomes das colunas (maiúsculo, sem espaços nas bordas)
    df = df_raw.copy()
    df.columns = [str(c).strip().upper() for c in df.columns]

    # conferências básicas
    colunas_necessarias = ["EVOLUCAO", "NU_IDADE_N", "CS_ESCOL_N"]
    faltando = [c for c in colunas_necessarias if c not in df.columns]
    if faltando:
        st.error(
            "As seguintes colunas não foram encontradas no banco do SINAN: "
            + ", ".join(faltando)
        )
        return

    # desfecho: óbito por dengue
    df = df[df["EVOLUCAO"].notna()].copy()
    df["Y"] = (df["EVOLUCAO"] == 2).astype(int)

    # ----- grupos etários: 0–19, 20–40, 41–60, >60 --------------------
    bins = [0, 20, 41, 61, math.inf]
    labels_idade = ["0–19 anos", "20–40 anos", "41–60 anos", ">60 anos"]

    df = df[df["NU_IDADE_N"].notna()].copy()
    df["IDADE_GRUPO"] = pd.cut(
        df["NU_IDADE_N"],
        bins=bins,
        labels=labels_idade,
        right=False,
    )

    # ----- escolaridade agrupada em 3 níveis ---------------------------
    # Agrupamento:
    #  1 -> Ensino médio incompleto
    #  2 -> Ensino médio completo a superior incompleto
    #  3 -> Ensino superior completo ou mais
    df = df[df["CS_ESCOL_N"].notna()].copy()
    df = df[df["CS_ESCOL_N"] != 0].copy()  # tira ignorados do modelo

    def _map_escol3(c):
        try:
            c = int(c)
        except Exception:
            return None
        if c == 6:
            return 1
        elif c in (7, 8):
            return 2
        elif c == 9:
            return 3
        else:
            return None  # demais categorias fora do modelo

    df["ESCOL3"] = df["CS_ESCOL_N"].apply(_map_escol3)

    df = df[df["ESCOL3"].notna()].copy()
    df["ESCOL3"] = df["ESCOL3"].astype(int)

    # garante ordem das categorias
    categorias_idade = labels_idade
    categorias_escol = [1, 2, 3]

    df["IDADE_GRUPO"] = pd.Categorical(
        df["IDADE_GRUPO"], categories=categorias_idade, ordered=True
    )
    df["ESCOL3"] = pd.Categorical(
        df["ESCOL3"], categories=categorias_escol, ordered=True
    )

    # dataset final para o modelo
    model_df = df[["Y", "IDADE_GRUPO", "ESCOL3"]].dropna()
    if model_df.empty:
        st.warning("Não há dados suficientes após aplicar filtros de idade e escolaridade.")
        return

    # ---------------- modelos logísticos ----------------
    res_idade_bruto, conv1, err1 = _fit_logit_seguro(
        "Y ~ C(IDADE_GRUPO)", data=model_df
    )
    res_escol_bruto, conv2, err2 = _fit_logit_seguro("Y ~ C(ESCOL3)", data=model_df)
    res_ajustado, conv3, err3 = _fit_logit_seguro(
        "Y ~ C(IDADE_GRUPO) + C(ESCOL3)", data=model_df
    )

    if any(r is None for r in (res_idade_bruto, res_escol_bruto, res_ajustado)):
        st.error(
            "Não foi possível ajustar um ou mais modelos logísticos. "
            f"Detalhes: {err1 or ''} {err2 or ''} {err3 or ''}"
        )
        return

    if not (conv1 and conv2 and conv3):
        st.warning(
            "Os modelos logísticos não convergiram totalmente. "
            "Interprete os valores de OR/IC95% da Tabela 3 com cautela "
            "(possível separação completa ou poucos óbitos em algumas categorias)."
        )

    # extrai ORs brutas e ajustadas
    idade_bruto = _extrair_or_por_variavel(
        res_idade_bruto, "IDADE_GRUPO", categorias_idade, ref_cat="0–19 anos"
    )
    idade_ajust = _extrair_or_por_variavel(
        res_ajustado, "IDADE_GRUPO", categorias_idade, ref_cat="0–19 anos"
    )

    escolaridade_labels = {
        1: "Ensino médio incompleto",
        2: "Ensino médio completo a superior incompleto",
        3: "Ensino superior completo ou mais",
    }

    escol_bruto = _extrair_or_por_variavel(
        res_escol_bruto, "ESCOL3", categorias_escol, ref_cat=1
    )
    escol_ajust = _extrair_or_por_variavel(
        res_ajustado, "ESCOL3", categorias_escol, ref_cat=1
    )

    # ---------------- monta tabela final ----------------
    linhas = []

    # Bloco Idade
    linhas.append(
        {
            "Variável": "Idade",
            "OR bruto (IC95%)": "",
            "P-valor bruto": "",
            "OR ajustado (IC95%)": "",
            "P-valor ajustado": "",
        }
    )
    for cat in categorias_idade:
        b = idade_bruto.get(cat, {})
        a = idade_ajust.get(cat, {})

        or_b = _fmt_or_ic(b.get("or"), b.get("lcl"), b.get("ucl"))
        or_a = _fmt_or_ic(a.get("or"), a.get("lcl"), a.get("ucl"))
        p_b = _fmt_p(b.get("p"))
        p_a = _fmt_p(a.get("p"))

        if cat == "0–19 anos":
            or_b = "1,00"
            or_a = "1,00"
            p_b = "-"
            p_a = "-"

        linhas.append(
            {
                "Variável": f"  {cat}",
                "OR bruto (IC95%)": or_b,
                "P-valor bruto": p_b,
                "OR ajustado (IC95%)": or_a,
                "P-valor ajustado": p_a,
            }
        )

    # Bloco Escolaridade
    linhas.append(
        {
            "Variável": "Nível de escolaridade",
            "OR bruto (IC95%)": "",
            "P-valor bruto": "",
            "OR ajustado (IC95%)": "",
            "P-valor ajustado": "",
        }
    )
    for cat in categorias_escol:
        rotulo = escolaridade_labels[cat]

        b = escol_bruto.get(cat, {})
        a = escol_ajust.get(cat, {})

        or_b = _fmt_or_ic(b.get("or"), b.get("lcl"), b.get("ucl"))
        or_a = _fmt_or_ic(a.get("or"), a.get("lcl"), a.get("ucl"))
        p_b = _fmt_p(b.get("p"))
        p_a = _fmt_p(a.get("p"))

        if cat == 1:
            or_b = "1,00"
            or_a = "1,00"
            p_b = "-"
            p_a = "-"

        linhas.append(
            {
                "Variável": f"  {rotulo}",
                "OR bruto (IC95%)": or_b,
                "P-valor bruto": p_b,
                "OR ajustado (IC95%)": or_a,
                "P-valor ajustado": p_a,
            }
        )

    tabela3 = pd.DataFrame(linhas)

    st.subheader("Tabela 3. Fatores de risco ajustados independentemente associados")
    st.markdown(
        """
        - Desfecho: **óbito por dengue** (EVOLUCAO = 2).  
        - **OR**: Razão de chances (Odds Ratio).  
        - **IC95%**: Intervalo de confiança de 95%.  
        - Categorias de referência têm OR = 1,00 e não apresentam IC/p-valor.
        """
    )

    st.dataframe(tabela3, width="stretch", height=600)

    csv_bytes = tabela3.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "Baixar Tabela 3 (CSV)",
        data=csv_bytes,
        file_name="tabela3_fatores_ajustados_DF.csv",
        mime="text/csv",
    )

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        tabela3.to_excel(writer, index=False, sheet_name="Tabela3")
    buf.seek(0)

    st.download_button(
        "Baixar Tabela 3 (Excel)",
        data=buf,
        file_name="tabela3_fatores_ajustados_DF.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
