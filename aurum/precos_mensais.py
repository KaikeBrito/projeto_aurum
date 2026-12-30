"""Preços: série diária por ticker -> painel mensal sem preencher o passado."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from . import configuracoes

log = logging.getLogger(__name__)


def daily_to_monthly(daily: pd.DataFrame, max_move: float = configuracoes.MAX_DAILY_MOVE) -> pd.DataFrame:
    """Converte uma série diária (date, Adj Close, Volume) em barras de fim de mês.

    O retorno mensal é o produto dos retornos diários válidos; um salto diário
    acima de `max_move` (erro de ajuste) é zerado, sem excluir o papel inteiro.
    A volatilidade é o desvio-padrão amostral dos últimos VOL_WINDOW retornos, anualizado.
    """
    frame = daily.dropna(subset=["Adj Close"]).sort_values("date").drop_duplicates("date")
    # Dia sem negócio (volume zero) é preço repetido pela fonte, às vezes por anos antes da estreia.
    frame = frame[frame["Volume"] > 0]
    frame = frame.set_index(pd.to_datetime(frame["date"]))
    returns = frame["Adj Close"].pct_change()
    bad = returns.abs() > max_move
    clean = returns.mask(bad)
    vol = clean.rolling(configuracoes.VOL_WINDOW, min_periods=configuracoes.VOL_MIN_OBS).std() * np.sqrt(252)
    monthly = pd.DataFrame(
        {
            "retorno": (1 + clean.fillna(0)).resample("ME").prod(min_count=1) - 1,
            "volatilidade": vol.resample("ME").last(),
            "volume_fin": (frame["Adj Close"] * frame["Volume"]).resample("ME").median(),
            "pregoes": frame["Adj Close"].resample("ME").count(),
            "saltos_descartados": bad.resample("ME").sum(),
        }
    )
    return monthly[monthly["pregoes"] > 0]


def normalize_columns(raw: pd.DataFrame) -> pd.DataFrame:
    """Aceita os dois formatos já baixados pelo projeto.

    Parte dos arquivos tem colunas como "('Close', 'RADL3.SA')" e não tem `Adj Close`:
    foi baixada com ajuste automático, então `Close` já é o preço ajustado.
    """
    if "date" not in raw.columns and "('date', '')" not in raw.columns:
        raw = raw.reset_index()
    names = {c: str(c).split("'")[1] if str(c).startswith("(") else str(c) for c in raw.columns}
    out = raw.rename(columns=names).rename(columns={"Date": "date"})
    if "Adj Close" not in out.columns:
        out = out.assign(**{"Adj Close": out["Close"]})
    return out


def load_monthly_prices(tickers: list[str]) -> tuple[pd.DataFrame, list[str]]:
    """Painel longo (date, ticker, ...) e a lista de tickers sem arquivo de preço."""
    panels, missing = [], []
    for ticker in tickers:
        path = configuracoes.EXTRA_PRICES_DIR / f"{ticker}.SA.parquet"
        if not path.exists():
            path = configuracoes.DATA_DIR / "historical" / f"{ticker}.SA.parquet"
        if not path.exists():
            missing.append(ticker)
            continue
        raw = normalize_columns(pd.read_parquet(path))
        monthly = daily_to_monthly(raw).rename_axis("date").reset_index()
        if monthly.empty:  # arquivo existe, mas o download não trouxe preço nenhum
            missing.append(ticker)
            continue
        panels.append(monthly.assign(ticker=ticker))
    if missing:
        log.warning("Sem preço (arquivo ausente ou vazio): %s", ", ".join(missing))
    if not panels:
        raise FileNotFoundError(
            f"Nenhum preço em {configuracoes.DATA_DIR / 'historical'}. Rode os notebooks de "
            "notebooks/coleta/ ou aponte AURUM_DATA_DIR para a pasta que já tem os dados."
        )
    return pd.concat(panels, ignore_index=True), missing
