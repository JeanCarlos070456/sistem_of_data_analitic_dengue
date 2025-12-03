# curvas.py
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from data_sinan import load_sinan


@st.cache_data
def get_curvas_epi(anos=None):
    """
    Retorna um DataFrame com contagens semanais de:
    - casos
    - hospitalizações
    - óbitos
    para o DF (dados já vêm filtrados no load_sinan).
    """
    df = load_sinan(anos)

    if df.empty:
        return df

    df = df.copy()

    # 1) Data de referência: início de sintomas, senão notificação
    if "DT_SIN_PRI" in df.columns:
        df["data_ref"] = df["DT_SIN_PRI"]
    elif "DT_NOTIFIC" in df.columns:
        df["data_ref"] = df["DT_NOTIFIC"]
    else:
        raise ValueError("Não encontrei DT_SIN_PRI nem DT_NOTIFIC no banco.")

    df = df.dropna(subset=["data_ref"])

    # garantir tipo datetime
    df["data_ref"] = pd.to_datetime(df["data_ref"], errors="coerce")
    df = df.dropna(subset=["data_ref"])

    # 2) Ano e semana epidemiológica (ISO week serve bem aqui)
    iso = df["data_ref"].dt.isocalendar()
    df["ano_epi"] = iso["year"]
    df["semana"] = iso["week"]

    # 3) flags para contagem
    df["is_caso"] = 1

    # coluna de hospitalização pode ter outro nome; ajuste se necessário
    if "HOSPITALIZ" in df.columns:
        df["is_hosp"] = df["HOSPITALIZ"].astype(str).eq("1")
    else:
        df["is_hosp"] = False

    if "EVOLUCAO" in df.columns:
        df["is_obito"] = df["EVOLUCAO"].astype(str).eq("2")
    else:
        df["is_obito"] = False

    # 4) agregação por ano_epi + semana
    curvas = (
        df.groupby(["ano_epi", "semana"], as_index=False)
          .agg(
              casos=("is_caso", "sum"),
              hospitalizados=("is_hosp", "sum"),
              obitos=("is_obito", "sum"),
          )
    )

    # ordenar temporalmente
    curvas = curvas.sort_values(["ano_epi", "semana"])

    # rótulo pra usar no eixo X, tipo "2019-01", "2019-02", ...
    curvas["label"] = (
        curvas["ano_epi"].astype(str)
        + "-"
        + curvas["semana"].astype(str).str.zfill(2)
    )

    return curvas


def render_curvas_page(anos_sel):
    """
    Página de curvas epidêmicas:
    - A: casos
    - B: hospitalizações
    - C: óbitos
    eixo X compartilhado (aparece só em C).
    """
    curvas = get_curvas_epi(anos_sel)

    if curvas.empty:
        st.warning("Nenhum dado disponível para gerar curvas epidêmicas.")
        return

    st.subheader("Curvas epidêmicas – DF (Semana epidemiológica, 2019–2024)")
    st.caption("Data de referência: início de sintomas (DT_SIN_PRI); se ausente, DT_NOTIFIC.")

    # ordena
    curvas = curvas.sort_values(["ano_epi", "semana"]).reset_index(drop=True)

    x = range(len(curvas))

    fig, axes = plt.subplots(3, 1, sharex=True, figsize=(12, 8))

    # Painel A – Casos
    axes[0].plot(x, curvas["casos"])
    axes[0].set_ylabel("Casos")
    axes[0].text(0.01, 0.9, "A - Casos", transform=axes[0].transAxes, fontweight="bold")

    # Painel B – Hospitalizações
    axes[1].plot(x, curvas["hospitalizados"])
    axes[1].set_ylabel("Hospitalizações")
    axes[1].text(0.01, 0.9, "B - Hospitalizações", transform=axes[1].transAxes, fontweight="bold")

    # Painel C – Óbitos
    axes[2].plot(x, curvas["obitos"])
    axes[2].set_ylabel("Óbitos")
    axes[2].set_xlabel("Semana epidemiológica (ano-semana)")
    axes[2].text(0.01, 0.9, "C - Óbitos", transform=axes[2].transAxes, fontweight="bold")

    # X só aparece embaixo: rótulos espaçados pra não virar carnaval
    passo = max(1, len(curvas) // 20)  # no máx ~20 labels
    xticks_pos = list(range(0, len(curvas), passo))
    xticks_labels = curvas["label"].iloc[xticks_pos]

    axes[2].set_xticks(xticks_pos)
    axes[2].set_xticklabels(xticks_labels, rotation=45, ha="right")

    fig.tight_layout()
    st.pyplot(fig)

    st.markdown("#### Dados em tabela (resumo semanal)")
    st.dataframe(curvas, width="stretch", height=400)

    # botão pra baixar as curvas semanais
    csv_bytes = curvas.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "Baixar curvas (semanas, casos, hospitalizações, óbitos) em CSV",
        data=csv_bytes,
        file_name="curvas_epidemicas_DF.csv",
        mime="text/csv",
    )
