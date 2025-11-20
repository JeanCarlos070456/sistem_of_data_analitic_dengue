from pathlib import Path
from pysus.utilities.readdbc import read_dbc
import pandas as pd

# pasta onde estão os .dbc (relativa ao script)
DATA_DIR = Path("data")

def main():
    # lista todos os .dbc na pasta data
    dbc_files = sorted(DATA_DIR.glob("*.dbc"))

    if not dbc_files:
        print("Nenhum arquivo .dbc encontrado na pasta 'data'.")
        return

    print("Arquivos encontrados:")
    for f in dbc_files:
        print(" -", f.name)

    dfs = []

    for f in dbc_files:
        print(f"\nLendo DBC: {f.name} ...")
        df = read_dbc(str(f), encoding="latin-1")
        df["arquivo_origem"] = f.name  # pra saber de qual arquivo veio cada linha
        print("Shape:", df.shape)
        dfs.append(df)

    # concatena tudo
    df_all = pd.concat(dfs, ignore_index=True)
    print("\nShape TOTAL:", df_all.shape)

    # salva amostra e completo
    df_all.head(1000).to_csv("dengue_todos_amostra.csv", index=False)
    df_all.to_csv("dengue_todos_completo.csv", index=False)

    print("\nArquivos gerados:")
    print(" - dengue_todos_amostra.csv")
    print(" - dengue_todos_completo.csv")

if __name__ == "__main__":
    main()

