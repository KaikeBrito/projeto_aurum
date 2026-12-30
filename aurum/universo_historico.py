"""Universo de cada época, reconstruído com as cotações históricas da B3 (COTAHIST).

É uma APROXIMAÇÃO do Ibovespa: aplica a regra de negociabilidade do índice sobre os 12 meses
anteriores a cada rebalanceamento (janeiro, maio e setembro). Não é a carteira oficial.
"""
from __future__ import annotations

import logging
import zipfile
from pathlib import Path

import pandas as pd

from . import configuracoes

log = logging.getLogger(__name__)

# Posições do layout oficial (início e fim, base zero).
FIELDS = {"date": (2, 10), "ticker": (12, 24), "trades": (147, 152), "close": (108, 121),
          "volume": (170, 188), "quote_factor": (210, 217)}


def parse_line(line: str) -> dict | None:
    """Uma linha do arquivo. Só interessa ação ou unit no lote padrão do mercado à vista."""
    if line[0:2] != "01" or line[10:12] != "02" or line[24:27] != "010":
        return None
    raw = {name: line[a:b] for name, (a, b) in FIELDS.items()}
    return {
        "date": raw["date"], "ticker": raw["ticker"].strip(), "trades": int(raw["trades"]),
        # preços e volume vêm com 2 casas implícitas; fator 1000 = cotação por lote de mil
        "close": int(raw["close"]) / 100 / int(raw["quote_factor"]),
        "volume": int(raw["volume"]) / 100,
    }


def read_cotahist(folder: Path = configuracoes.COTAHIST_DIR) -> pd.DataFrame:
    """Todas as cotações diárias dos arquivos anuais da pasta."""
    files = sorted(folder.glob("COTAHIST_A*.ZIP"))
    if not files:
        raise FileNotFoundError(f"Nenhum COTAHIST_A*.ZIP em {folder}.")
    frames = []
    for path in files:
        with zipfile.ZipFile(path) as archive, archive.open(archive.namelist()[0]) as handle:
            rows = [row for line in handle if (row := parse_line(line.decode("latin-1")))]
        frames.append(pd.DataFrame(rows))
        log.info("%s: %d linhas", path.name, len(rows))
    data = pd.concat(frames, ignore_index=True)
    data["date"] = pd.to_datetime(data["date"], format="%Y%m%d")
    return data


def select_members(window: pd.DataFrame) -> list[str]:
    """Aplica a regra do índice a uma janela de cotações diárias.

    IN = (negócios do papel / total)^(1/3) * (volume do papel / total)^(2/3)
    Entram os maiores IN até somar 85%, com presença em 95% dos pregões, ao menos 0,1% do
    volume e preço médio a partir de R$ 1.
    """
    window = window[~window["ticker"].str.endswith(configuracoes.BDR_SUFFIXES)]
    sessions = window["date"].nunique()
    stocks = window.groupby("ticker").agg(
        trades=("trades", "sum"), volume=("volume", "sum"), days=("date", "nunique"), price=("close", "mean"))
    volume_share = stocks["volume"] / stocks["volume"].sum()
    stocks["index"] = (stocks["trades"] / stocks["trades"].sum()) ** (1 / 3) * volume_share ** (2 / 3)
    stocks = stocks.sort_values("index", ascending=False)
    cumulative_before = stocks["index"].cumsum().shift(1, fill_value=0) / stocks["index"].sum()
    keep = (
        (cumulative_before < configuracoes.INDEX_COVERAGE)
        & (stocks["days"] >= configuracoes.INDEX_PRESENCE * sessions)
        & (volume_share.reindex(stocks.index) >= configuracoes.INDEX_MIN_VOLUME_SHARE)
        & (stocks["price"] >= 1.0)
    )
    return stocks.index[keep].tolist()


def membership(quotes: pd.DataFrame, start: str = configuracoes.START) -> pd.DataFrame:
    """Uma linha por (mês, papel) do universo vigente, decidido só com dados anteriores."""
    months = pd.date_range(start, quotes["date"].max(), freq="MS")
    rows, current = [], []
    for month in months:
        if month.month in configuracoes.REBALANCE_MONTHS:
            window = quotes[(quotes["date"] >= month - pd.DateOffset(years=1)) & (quotes["date"] < month)]
            current = select_members(window)
        rows += [{"date": month + pd.offsets.MonthEnd(0), "ticker": ticker} for ticker in current]
    return pd.DataFrame(rows)


def monthly_price_returns(quotes: pd.DataFrame) -> pd.DataFrame:
    """Retorno mensal de PREÇO (sem proventos), igual para quem saiu e quem ficou na bolsa.

    Variações diárias acima de SPLIT_MOVE são tratadas como desdobramento ou grupamento.
    """
    daily = quotes.sort_values(["ticker", "date"])
    change = daily.groupby("ticker")["close"].pct_change()
    daily = daily.assign(change=change.mask(change.abs() > configuracoes.SPLIT_MOVE, 0.0).fillna(0.0) + 1,
                         month=daily["date"] + pd.offsets.MonthEnd(0))
    result = daily.groupby(["month", "ticker"])["change"].prod() - 1
    return result.rename("retorno").reset_index().rename(columns={"month": "date"})


def equal_weight_returns(members: pd.DataFrame, returns: pd.DataFrame) -> pd.Series:
    """Carteira em pesos iguais: escolhida no mês t, ganha o retorno de t+1."""
    held = members.assign(date=members["date"] + pd.offsets.MonthEnd(1))
    merged = held.merge(returns, on=["date", "ticker"], how="inner")
    return merged.groupby("date")["retorno"].mean()
