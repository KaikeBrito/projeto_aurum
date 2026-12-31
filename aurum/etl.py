"""Transformação e carga: dos arquivos brutos para tabelas tratadas em dados/processados/."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import configuracoes, dividendos, eventos_ipe, fator_valor, setor

# tabela -> colunas que identificam uma linha
TABLES = {
    "acoes": ["CNPJ_CIA", "conhecido_em", "aprovacao"],
    "tesouraria": [],
    "dividendos": ["CNPJ_CIA", "ano"],
    "setores": ["CNPJ_CIA"],
    "eventos": ["CNPJ_CIA", "Data_Referencia", "Categoria", "Assunto"],
}


def transform() -> dict[str, pd.DataFrame]:
    """Lê os arquivos brutos e aplica as regras de limpeza de cada fonte."""
    columns = ["CNPJ_CIA", "Data_Referencia", "Categoria", "Assunto", "entrega"]
    return {
        "acoes": fator_valor.share_history(fator_valor.read_fre()),
        "tesouraria": fator_valor.treasury_ratio(),
        "dividendos": dividendos.annual_dividends(),
        "setores": setor.load_sectors().rename("grupo").reset_index(),
        "eventos": eventos_ipe.read_ipe()[columns].reset_index(drop=True),
    }


def quality_report(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Linhas, empresas, período, chaves repetidas e vazios de cada tabela."""
    rows = {}
    for name, data in tables.items():
        dates = [c for c in ("conhecido_em", "entrega") if c in data]
        period = data[dates[0]] if dates else data.get("ano")
        rows[name] = {
            "linhas": len(data), "empresas": data["CNPJ_CIA"].nunique(),
            "de": None if period is None else str(period.min())[:10],
            "ate": None if period is None else str(period.max())[:10],
            "chaves_repetidas": int(data.duplicated(TABLES[name]).sum()) if TABLES[name] else 0,
            "cnpj_invalido": int((~data["CNPJ_CIA"].str.fullmatch(r"\d{14}")).sum()),
        }
    return pd.DataFrame(rows).T


def validate(tables: dict[str, pd.DataFrame]) -> None:
    """Impede a carga de tabela vazia, com chave repetida ou CNPJ mal formado."""
    missing = set(TABLES) - set(tables)
    if missing:
        raise ValueError(f"Tabelas ausentes: {sorted(missing)}")
    for name, row in quality_report(tables).iterrows():
        if not row["linhas"] or row["chaves_repetidas"] or row["cnpj_invalido"]:
            raise ValueError(f"Tabela {name} reprovada: {row.to_dict()}")


def load(tables: dict[str, pd.DataFrame], folder: Path = configuracoes.PROCESSED_DIR) -> None:
    validate(tables)
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in tables.items():
        data.to_parquet(folder / f"{name}.parquet", index=False)


def read_processed(folder: Path = configuracoes.PROCESSED_DIR) -> dict[str, pd.DataFrame]:
    paths = {name: folder / f"{name}.parquet" for name in TABLES}
    absent = [p.name for p in paths.values() if not p.exists()]
    if absent:
        raise FileNotFoundError(f"Faltam {absent} em {folder}. Rode notebooks/coleta/11_tratar_dados_complementares.")
    return {name: pd.read_parquet(path) for name, path in paths.items()}
