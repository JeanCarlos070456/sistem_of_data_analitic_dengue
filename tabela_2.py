# tabela_2.py
import io
import math

import pandas as pd
import streamlit as st

from data_sinan import load_sinan


# ----------------- utilidades estatísticas -----------------


def _normal_cdf(z: float) -> float:
    """CDF da normal padrão sem usar SciPy."""
    return 0.5 * math.erfc(-z / math.sqrt(2.0))


def _or_ci_p(a: float, b: float, c: float, d: float):
    """
    Calcula OR, IC95% e p-valor (Wald) para uma tabela 2x2:

              Caso      Controle
    Cat       a         b
    Ref       c         d

    Usa correção de 0,5 se houver zero em alguma célula.
    """
    a0, b0, c0, d0 = float(a), float(b), float(c), float(d)

    if min(a0, b0, c0, d0) == 0:
        a0 += 0.5
        b0 += 0.5
        c0 += 0.5
        d0 += 0.5

    or_ = (a0 * d0) / (b0 * c0)
    ln_or = math.log(or_)
    se = math.sqrt(1.0 / a0 + 1.0 / b0 + 1.0 / c0 + 1.0 / d0)

    z = ln_or / se
    p = 2.0 * (1.0 - _normal_cdf(abs(z)))

    lcl = math.exp(ln_or - 1.96 * se)
    ucl = math.exp(ln_or + 1.96 * se)

    return or_, lcl, ucl, p


# ----------------- blocos da tabela bivariada -----------------


def _add_bloco_bivariado(
    linhas: list,
    df: pd.DataFrame,
    casos: pd.DataFrame,
    controles: pd.DataFrame,
    col: str,
    titulo_bloco: str,
    mapa: dict,
    ignore_codes=None,
    ref_code=None,
):
    """
    Adiciona um bloco (Sexo, Raça/cor, etc.) à Tabela 2.

    - df: todos os registros (casos + controles)
    - casos: subset de df com evolução == 2
    - controles: subset de df com evolução != 2
    - col: nome da coluna a analisar
    - titulo_bloco: texto do cabeçalho do bloco
    - mapa: dict código -> rótulo
    - ignore_codes: códigos que aparecem na tabela, mas NÃO entram no OR/p-valor
    - ref_code: código da categoria de referência (OR = 1,00)
    """
    if col not in df.columns:
        return

    ignore_codes = set(ignore_codes or [])

    # linha de título do bloco
    linhas.append(
        {
            "Características": titulo_bloco,
            "Casos n(%)": "",
            "Controles n(%)": "",
            "OR (IC95%)": "",
            "p-valor": "",
        }
    )

    # máscaras para tirar ignorados dos cálculos
    mask_casos_valid = casos[col].notna() & ~casos[col].isin(ignore_codes)
    mask_controles_valid = controles[col].notna() & ~controles[col].isin(
        ignore_codes
    )

    casos_valid = casos[mask_casos_valid]
    controles_valid = controles[mask_controles_valid]

    total_casos_valid = len(casos_valid)
    total_controles_valid = len(controles_valid)

    # categorias na ordem do mapa
    valores_observados = df[col].dropna().unique().tolist()
    categorias = [c for c in mapa.keys() if c in valores_observados]

    for cat in categorias:
        label = mapa.get(cat, str(cat))

        n_casos = int((casos[col] == cat).sum())
        n_controles = int((controles[col] == cat).sum())

        if cat in ignore_codes or total_casos_valid == 0 or total_controles_valid == 0:
            casos_perc = ""
            controles_perc = ""
            or_str = ""
            ci_str = ""
            p_str = ""
        else:
            casos_perc = (
                f"{(n_casos / total_casos_valid * 100):.1f}"
                if total_casos_valid
                else ""
            )
            controles_perc = (
                f"{(n_controles / total_controles_valid * 100):.1f}"
                if total_controles_valid
                else ""
            )

            if ref_code is not None and cat == ref_code:
                or_str = "1,00"
                ci_str = "-"
                p_str = "-"
            elif ref_code is None:
                or_str = ""
                ci_str = ""
                p_str = ""
            else:
                # contagens da categoria de referência (sem ignorados)
                n_casos_ref = int((casos_valid[col] == ref_code).sum())
                n_controles_ref = int((controles_valid[col] == ref_code).sum())

                if n_casos_ref == 0 and n_controles_ref == 0:
                    or_str = ""
                    ci_str = ""
                    p_str = ""
                else:
                    or_, lcl, ucl, p = _or_ci_p(
                        n_casos, n_controles, n_casos_ref, n_controles_ref
                    )
                    or_str = f"{or_:.2f}".replace(".", ",")
                    ci_str = f"{lcl:.2f}–{ucl:.2f}".replace(".", ",")
                    p_str = f"{p:.3f}".replace(".", ",")

        # monta linha
        if casos_perc != "":
            casos_txt = f"{n_casos} ({casos_perc.replace('.', ',')})"
        else:
            casos_txt = str(n_casos)

        if controles_perc != "":
            controles_txt = f"{n_controles} ({controles_perc.replace('.', ',')})"
        else:
            controles_txt = str(n_controles)

        linhas.append(
            {
                "Características": f"  {label}",
                "Casos n(%)": casos_txt,
                "Controles n(%)": controles_txt,
                "OR (IC95%)": f"{or_str} ({ci_str})" if or_str and ci_str else or_str,
                "p-valor": p_str,
            }
        )


# ----------------- render da página -----------------


def render_tabela2_page(anos_sel):
    """
    Página da Tabela 2 – Análise bivariada.

    - Caso     = evolução == 2 (óbito por dengue)
    - Controle = evolução != 2
    """
    df_raw = load_sinan(anos_sel)

    if df_raw.empty:
        st.warning("Nenhum registro encontrado para os anos selecionados (DF).")
        return

    # NORMALIZA os nomes das colunas: tira espaços e deixa maiúsculo
    df = df_raw.copy()
    df.columns = [str(c).strip().upper() for c in df.columns]

    # localizar a coluna de evolução (EVOLUCAO, EVOLUACAO ou similar)
    evol_col = None
    for cand in ["EVOLUCAO", "EVOLUACAO"]:
        if cand in df.columns:
            evol_col = cand
            break
    if evol_col is None:
        for c in df.columns:
            if "EVOLU" in c:
                evol_col = c
                break

    if evol_col is None:
        st.error(
            "Não foi possível identificar a coluna de evolução "
            "(por exemplo, 'EVOLUCAO')."
        )
        return

    # checar colunas usadas nos blocos
    if "CS_SEXO" not in df.columns:
        st.warning("Coluna 'CS_SEXO' não encontrada – bloco de sexo será omitido.")
    if "CS_RACA" not in df.columns:
        st.warning("Coluna 'CS_RACA' não encontrada – bloco de raça/cor será omitido.")
    if "NU_IDADE_N" not in df.columns:
        st.warning("Coluna 'NU_IDADE_N' não encontrada – bloco de idade será omitido.")
    if "CS_ESCOL_N" not in df.columns:
        st.warning(
            "Coluna 'CS_ESCOL_N' não encontrada – bloco de escolaridade será omitido."
        )

    df = df[df[evol_col].notna()].copy()

    casos = df[df[evol_col] == 2].copy()      # óbitos
    controles = df[df[evol_col] != 2].copy()  # demais

    if casos.empty or controles.empty:
        st.warning("Não há dados suficientes de casos/controles para a coluna de evolução.")
        return

    # -------- faixas etárias (0–19, 20–40, 41–60, >60) --------
    if "NU_IDADE_N" in df.columns:
        bins = [0, 20, 41, 61, math.inf]
        labels = ["0–19 anos", "20–40 anos", "41–60 anos", ">60 anos"]
        df["FAIXA_ETARIA"] = pd.cut(
            df["NU_IDADE_N"], bins=bins, labels=labels, right=False
        )
        casos["FAIXA_ETARIA"] = pd.cut(
            casos["NU_IDADE_N"], bins=bins, labels=labels, right=False
        )
        controles["FAIXA_ETARIA"] = pd.cut(
            controles["NU_IDADE_N"], bins=bins, labels=labels, right=False
        )

    linhas = []

    # ---------------- Sexo ----------------
    if "CS_SEXO" in df.columns:
        mapa_sexo = {
            "F": "Feminino",
            "M": "Masculino",
            "I": "Ignorado",
        }
        _add_bloco_bivariado(
            linhas,
            df,
            casos,
            controles,
            col="CS_SEXO",
            titulo_bloco="Sexo",
            mapa=mapa_sexo,
            ignore_codes={"I"},
            ref_code="F",  # referência = feminino
        )

    # ---------------- Raça/cor ----------------
    if "CS_RACA" in df.columns:
        mapa_raca = {
            1: "Branca",
            2: "Preta",
            3: "Amarela",
            4: "Parda",
            5: "Indígena",
            9: "Ignorado",
        }
        _add_bloco_bivariado(
            linhas,
            df,
            casos,
            controles,
            col="CS_RACA",
            titulo_bloco="Raça/cor da pele",
            mapa=mapa_raca,
            ignore_codes={9},
            ref_code=1,  # referência = branca
        )

    # ---------------- Faixa etária ----------------
    if "FAIXA_ETARIA" in df.columns:
        mapa_age = {
            "0–19 anos": "0–19 anos",
            "20–40 anos": "20–40 anos",
            "41–60 anos": "41–60 anos",
            ">60 anos": ">60 anos",
        }
        _add_bloco_bivariado(
            linhas,
            df,
            casos,
            controles,
            col="FAIXA_ETARIA",
            titulo_bloco="Faixas etárias",
            mapa=mapa_age,
            ignore_codes=set(),
            ref_code="0–19 anos",
        )

    # ---------------- Escolaridade ----------------
    if "CS_ESCOL_N" in df.columns:
        mapa_escol = {
            0: "Ignorado",
            1: "Analfabeto",
            2: "1ª–4ª série incompleta",
            3: "4ª série completa",
            4: "5ª–8ª série incompleta",
            5: "Ensino fundamental completo",
            6: "Ensino médio incompleto",
            7: "Ensino médio completo",
            8: "Superior incompleto",
            9: "Superior completo",
        }
        _add_bloco_bivariado(
            linhas,
            df,
            casos,
            controles,
            col="CS_ESCOL_N",
            titulo_bloco="Escolaridade",
            mapa=mapa_escol,
            ignore_codes={0},
            ref_code=6,  # exemplo: ensino médio incompleto como referência
        )

    tabela2 = pd.DataFrame(linhas)

    st.subheader("Tabela 2 – Análise bivariada")
    st.markdown(
        f"""
        - **Caso**: `{evol_col} = 2` (óbito por dengue)  
        - **Controle**: `{evol_col} ≠ 2`  
        - Categorias marcadas como *Ignorado* aparecem na tabela,
          mas são excluídas dos cálculos de OR, IC95% e p-valor.
        """
    )

    st.dataframe(tabela2, width="stretch", height=700)

    # downloads
    csv_bytes = tabela2.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "Baixar Tabela 2 (CSV)",
        data=csv_bytes,
        file_name="tabela2_bivariada_DF.csv",
        mime="text/csv",
    )

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        tabela2.to_excel(writer, index=False, sheet_name="Tabela2")
    buf.seek(0)

    st.download_button(
        "Baixar Tabela 2 (Excel)",
        data=buf,
        file_name="tabela2_bivariada_DF.xlsx",
        mime=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
    )
