# transformation.py
"""
Converte um arquivo DBF (SINAN) para Excel (.xlsx) e salva em data-SINAN.

Uso básico:
1) Ajuste a constante DBF_PATH abaixo para o arquivo que deseja converter.
2) Rode:
   python transformation.py
"""

from pathlib import Path
from typing import Optional

import pandas as pd
from dbfread import DBF


# =========================
# CONFIG: selecione aqui o DBF que deseja converter
# =========================
# Exemplo: "data-SINAN/DENGBR19.dbf"
DBF_PATH = Path("data-SINAN") / "DENGBR20.dbf"   # <-- SÓ TROCAR O NOME DO ARQUIVO AQUI


def dbf_to_excel(
    dbf_path: Path,
    out_dir: Optional[Path] = None,
    encoding: str = "latin-1",
) -> Path:
    """
    Converte um arquivo .dbf em .xlsx.

    - dbf_path: caminho completo do DBF de entrada
    - out_dir: diretório de saída (se None, usa a própria pasta do DBF)
    - encoding: encoding do DBF (latin-1 funciona bem pro SINAN na maior parte dos casos)
    """
    if out_dir is None:
        out_dir = dbf_path.parent

    if not dbf_path.exists():
        raise FileNotFoundError(f"Arquivo DBF não encontrado: {dbf_path}")

    # Lê o DBF inteiro na memória
    table = DBF(str(dbf_path), encoding=encoding, load=True)

    # Converte para DataFrame
    df = pd.DataFrame(iter(table))

    # Garante que o diretório de saída existe
    out_dir.mkdir(parents=True, exist_ok=True)

    # Nome de saída: mesmo nome, extensão .xlsx
    out_path = out_dir / f"{dbf_path.stem}.xlsx"

    # Salva em Excel
    df.to_excel(out_path, index=False)

    return out_path


if __name__ == "__main__":
    saida = dbf_to_excel(DBF_PATH)
    print(f"Arquivo convertido e salvo em: {saida}")
