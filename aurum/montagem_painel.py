"""Monta o painel mensal (empresa x data) usado pelos notebooks."""
from __future__ import annotations

import logging

import pandas as pd

from . import fundamentos_cvm, precos_mensais, score_qualidade, configuracoes, universo_ibovespa

log = logging.getLogger(__name__)


def ticker_map(tickers: list[str]) -> pd.DataFrame:
    """Ticker -> CNPJ, a partir do mapeamento já gerado pelo projeto."""
    mapping = pd.read_parquet(configuracoes.DATA_DIR / "dados_mapeamento" / "mapa_ticker_cnpj_automatizado.parquet")
    mapping["ticker"] = mapping["ticker"].str.replace(".SA", "", regex=False)
    mapping["CNPJ_CIA"] = mapping["CNPJ"].astype(str).str.replace(r"\D", "", regex=True).str.zfill(14)
    return mapping.loc[mapping["ticker"].isin(tickers), ["ticker", "CNPJ_CIA"]].drop_duplicates("ticker")


def point_in_time(monthly: pd.DataFrame, fund: pd.DataFrame) -> pd.DataFrame:
    """Junta a cada fim de mês o último balanço já entregue (merge_asof para trás).

    Balanço mais velho que MAX_FILING_AGE_DAYS é descartado.
    """
    # Se um balanço antigo for entregue depois de um mais novo, ele não o substitui.
    ordered = fund.sort_values(["CNPJ_CIA", "disponivel_em", "dt_fim"])
    newest = ordered.groupby("CNPJ_CIA")["dt_fim"].cummax()
    ordered = ordered[ordered["dt_fim"] == newest].sort_values("disponivel_em")
    monthly = monthly.assign(date=monthly["date"].astype("datetime64[ns]"))
    ordered = ordered.assign(disponivel_em=ordered["disponivel_em"].astype("datetime64[ns]"))
    merged = pd.merge_asof(monthly.sort_values("date"), ordered, left_on="date", right_on="disponivel_em",
                           by="CNPJ_CIA", direction="backward")
    stale = (merged["date"] - merged["dt_fim"]).dt.days > configuracoes.MAX_FILING_AGE_DAYS
    merged.loc[stale, list(configuracoes.WEIGHTS.keys() - {"volatilidade"})] = float("nan")
    return merged


def build_panel() -> pd.DataFrame:
    """Universo Ibovespa -> preços mensais -> fundamentos -> score -> retorno futuro."""
    tickers = universo_ibovespa.load_universe()["ticker"].tolist()
    monthly, _ = precos_mensais.load_monthly_prices(tickers)
    monthly = monthly.merge(ticker_map(tickers), on="ticker", how="inner")
    fund = fundamentos_cvm.build_fundamentals(set(monthly["CNPJ_CIA"]))
    panel = point_in_time(monthly, fund)
    # Só meses completos e a partir do início definido.
    panel = panel[(panel["date"] >= configuracoes.START) & (panel["date"] <= last_full_month(monthly))]
    panel = score_qualidade.score(panel).sort_values(["ticker", "date"]).reset_index(drop=True)
    panel["retorno_futuro"] = next_month_return(panel)
    return panel


def next_month_return(panel: pd.DataFrame) -> pd.Series:
    """Retorno do mês de calendário seguinte; vazio quando há um buraco na série."""
    by_ticker = panel.groupby("ticker")
    consecutive = by_ticker["date"].shift(-1) == panel["date"] + pd.offsets.MonthEnd(1)
    return by_ticker["retorno"].shift(-1).where(consecutive)


def last_full_month(monthly: pd.DataFrame) -> pd.Timestamp:
    """Último mês completo e com preço para quase todo o universo.

    Fica de fora o mês em curso e os meses em que só parte dos arquivos foi atualizada.
    """
    by_month = monthly.groupby("date")["pregoes"].agg(["median", "size"])
    complete = (by_month["median"] >= 15) & (by_month["size"] >= 0.9 * by_month["size"].max())
    return by_month[complete].index.max()


def load_benchmark() -> pd.Series:
    """Retorno mensal do Ibovespa (^BVSP, Yahoo Finance), com cache em outputs/."""
    cache = configuracoes.OUTPUT_DIR / "ibov_diario.csv"
    if not cache.exists():
        import yfinance as yf

        data = yf.download(configuracoes.BENCHMARK, start="2011-01-01", progress=False, auto_adjust=False)
        close = data["Close"].squeeze().rename("close")
        cache.parent.mkdir(parents=True, exist_ok=True)
        close.rename_axis("date").to_csv(cache)
    close = pd.read_csv(cache, parse_dates=["date"], index_col="date")["close"]
    return close.resample("ME").last().pct_change().dropna().rename("ibov")
