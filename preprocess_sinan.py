# preprocess_sinan.py
from pathlib import Path
import pandas as pd

DATA_DIR = Path("data")
OUT_DIR = Path("processed")
OUT_DIR.mkdir(exist_ok=True)

# anos que você quer
ANOS = [2019, 2020, 2021, 2022, 2023, 2024]

# colunas que vamos manter (pode aumentar essa lista depois)
COLS = [
    # identificação territorial
    "SG_UF",
    "ID_MN_RESI",       # código município
    "NM_MUNICIP",       # nome município (se existir)
    "ID_REGIONA",       # regional / RA, depende da ficha
    "ZONA",             # urbana/rural/periurbana

    # datas principais
    "DT_NOTIFIC",
    "DT_SIN_PRI",
    "DT_NASC",
    "DT_OBITO",

    # variáveis sociodemográficas
    "CS_SEXO",
    "NU_IDADE_N",
    "CS_RACA",
    "CS_ESCOL_N",

    # desfechos e classificação
    "CLASSI_FIN",
    "EVOLUCAO",

    # você pode ir colocando mais aqui
]

dfs = []

for ano in ANOS:
    sufixo = str(ano)[-2:]          # 2019 -> "19"
    nome = f"DENGBR{sufixo}.csv"
    path = DATA_DIR / nome

    if not path.exists():
        print(f"[AVISO] Arquivo não encontrado: {path}")
        continue

    print(f"\n===== {ano} =====")
    print(f"Lendo {path}...")

    # tenta ler só as colunas de interesse
    try:
        df = pd.read_csv(
            path,
            encoding="latin1",
            low_memory=False,
            usecols=lambda c: c in COLS,  # só mantém o que está em COLS
        )
    except Exception as e:
        print(f"[ERRO] ao ler {path}: {e}")
        continue

    print(f"  -> lidas {len(df):,} linhas, {len(df.columns)} colunas")

    df["ano"] = ano

    # filtra DF
    if "SG_UF" in df.columns:
        antes = len(df)
        df = df[df["SG_UF"].astype(str).isin(["DF", "53"])]
        print(f"  -> DF (SG_UF == 'DF' ou '53'): {len(df):,} linhas "
              f"(removidas {antes - len(df):,})")
    else:
        print("  [AVISO] Coluna SG_UF não encontrada; mantendo tudo.")
    
    if df.empty:
        print("  -> sem registros DF nesse ano, pulando.")
        continue

    dfs.append(df)

if not dfs:
    raise SystemExit("\nNenhum dado DF encontrado. Verifique CSVs.")

dengue_df = pd.concat(dfs, ignore_index=True)
print("\n====== RESUMO GERAL ======")
print(f"Total linhas DF (2019–2024): {len(dengue_df):,}")
print(f"Total colunas: {len(dengue_df.columns)}")
print("Colunas finais:", list(dengue_df.columns))

# converte datas
for col in ["DT_NOTIFIC", "DT_SIN_PRI", "DT_NASC", "DT_OBITO"]:
    if col in dengue_df.columns:
        dengue_df[col] = pd.to_datetime(dengue_df[col], errors="coerce")

out_path_parquet = OUT_DIR / "sinan_dengue_DF_2019_2024.parquet"

print("\nSalvando Parquet...")
dengue_df.to_parquet(out_path_parquet, index=False)

print("\nPronto.")
print("Arquivo gerado em:", OUT_DIR.resolve())
