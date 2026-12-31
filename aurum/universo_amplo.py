"""Universo amplo: toda ação com liquidez mínima, não só o índice."""
from __future__ import annotations

import zipfile
from pathlib import Path

import pandas as pd

from . import configuracoes

SHARE_CODE = r"[A-Z][A-Z0-9]{3}(3|4|5|6|11)"


def read_fca(folder: Path = configuracoes.FCA_DIR) -> pd.DataFrame:
    """Código de negociação -> CNPJ, de todos os formulários cadastrais (vale o ano mais recente)."""
    frames = []
    for path in sorted(folder.glob("fca_cia_aberta_*.zip")):
        year = path.stem.rsplit("_", 1)[1]
        with zipfile.ZipFile(path) as archive, archive.open(f"fca_cia_aberta_valor_mobiliario_{year}.csv") as handle:
            frames.append(pd.read_csv(handle, sep=";", encoding="latin1", dtype=str,
                                      usecols=["CNPJ_Companhia", "Codigo_Negociacao"]))
    if not frames:
        raise FileNotFoundError(f"Nenhum fca_cia_aberta_*.zip em {folder}.")
    data = pd.concat(frames, ignore_index=True)
    data = data.assign(ticker=data["Codigo_Negociacao"].str.upper().str.strip(),
                       CNPJ_CIA=data["CNPJ_Companhia"].str.replace(r"\D", "", regex=True).str.zfill(14))
    data = data[data["ticker"].str.fullmatch(SHARE_CODE, na=False)]
    return data.drop_duplicates("ticker", keep="last")[["ticker", "CNPJ_CIA"]]


def wide_ticker_map(tickers: list[str], sources: list[pd.DataFrame]) -> pd.DataFrame:
    """Liga cada código ao CNPJ. A primeira fonte da lista vence; sem o código exato, vale o da mesma empresa
    (mesmas 4 letras)."""
    known = pd.concat(sources)[["ticker", "CNPJ_CIA"]]
    exact = known.drop_duplicates("ticker").set_index("ticker")["CNPJ_CIA"]
    root = known.assign(raiz=known["ticker"].str[:4]).drop_duplicates("raiz").set_index("raiz")["CNPJ_CIA"]
    wanted = pd.Series(sorted(set(tickers)))
    cnpj = wanted.map(exact).fillna(wanted.str[:4].map(root))
    return pd.DataFrame({"ticker": wanted, "CNPJ_CIA": cnpj}).dropna().reset_index(drop=True)


def select_liquid(window: pd.DataFrame) -> list[str]:
    """Regra de liquidez numa janela de cotações diárias; um código por empresa."""
    window = window[~window["ticker"].str.endswith(configuracoes.BDR_SUFFIXES)]
    stocks = window.groupby("ticker").agg(days=("date", "nunique"), volume=("volume", "median"), price=("close", "mean"))
    keep = stocks[(stocks["days"] >= configuracoes.WIDE_PRESENCE * window["date"].nunique())
                  & (stocks["volume"] >= configuracoes.WIDE_MIN_DAILY_VOLUME) & (stocks["price"] >= 1.0)]
    keep = keep.sort_values("volume", ascending=False)
    return keep[~keep.index.str[:4].duplicated()].index.tolist()


def wide_membership(quotes: pd.DataFrame, start: str = configuracoes.START) -> pd.DataFrame:
    """Uma linha por (mês, ação), decidida só com os 12 meses anteriores."""
    rows, current = [], []
    for month in pd.date_range(start, quotes["date"].max(), freq="MS"):
        if month.month in configuracoes.REBALANCE_MONTHS:
            window = quotes[(quotes["date"] >= month - pd.DateOffset(years=1)) & (quotes["date"] < month)]
            current = select_liquid(window)
        rows += [{"date": month + pd.offsets.MonthEnd(0), "ticker": t} for t in current]
    return pd.DataFrame(rows)
