"""Monta o painel mensal (empresa x data) usado pelos notebooks."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from . import fundamentos_cvm, precos_mensais, score_qualidade, configuracoes, universo_ibovespa

log = logging.getLogger(__name__)


def ticker_map(tickers: list[str]) -> pd.DataFrame:
    """Ticker -> CNPJ: o mapeamento do projeto, corrigido e completado por CNPJ_FILE."""
    mapping = pd.read_parquet(configuracoes.DATA_DIR / "dados_mapeamento" / "mapa_ticker_cnpj_automatizado.parquet")
    mapping["ticker"] = mapping["ticker"].str.replace(".SA", "", regex=False)
    mapping["CNPJ_CIA"] = mapping["CNPJ"].astype(str).str.replace(r"\D", "", regex=True).str.zfill(14)
    manual = pd.read_csv(configuracoes.CNPJ_FILE, dtype=str).rename(columns={"cnpj": "CNPJ_CIA"})
    both = pd.concat([manual, mapping])[["ticker", "CNPJ_CIA"]]  # a tabela manual vem primeiro e vence
    return both[both["ticker"].isin(tickers)].drop_duplicates("ticker").reset_index(drop=True)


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
    """Universo Ibovespa de hoje -> preços mensais -> fundamentos -> score -> retorno futuro."""
    tickers = universo_ibovespa.load_universe()["ticker"].tolist()
    monthly, _ = precos_mensais.load_monthly_prices(tickers)
    monthly = monthly.merge(ticker_map(tickers), on="ticker", how="inner")
    fund = fundamentos_cvm.build_fundamentals(set(monthly["CNPJ_CIA"]))
    return finish_panel(point_in_time(monthly, fund), last_full_month(monthly))


def finish_panel(panel: pd.DataFrame, end: pd.Timestamp, members: pd.DataFrame | None = None) -> pd.DataFrame:
    """Recorta o período, calcula o score e o retorno do mês seguinte.

    Com `members` (date, ticker), o score compara cada ação só com o universo daquele mês.
    O retorno futuro é calculado antes do recorte: quem sai do índice continua com retorno.
    """
    # Momentum é calculado antes do recorte, para já existir nos primeiros meses do período.
    panel = panel.sort_values(["ticker", "date"]).reset_index(drop=True)
    panel["momentum"] = momentum(panel)
    panel = panel[(panel["date"] >= configuracoes.START) & (panel["date"] <= end)].reset_index(drop=True)
    panel["retorno_futuro"] = next_month_return(panel)
    if members is not None:
        members = members.assign(date=members["date"].astype(panel["date"].dtype))
        panel = panel.merge(members, on=["date", "ticker"], how="inner")
    return score_qualidade.score(panel).sort_values(["ticker", "date"]).reset_index(drop=True)


def build_historical_panels(quotes: pd.DataFrame, members: pd.DataFrame, end: pd.Timestamp,
                            mapping: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(todos os papéis que já fizeram parte, painel com score só dos membros de cada mês).

    Preços são os da B3, só preço (sem dividendos), iguais para quem saiu e quem ficou.
    """
    tickers = sorted(set(members["ticker"]))
    if mapping is None:
        tickers = sorted(set(tickers) | set(universo_ibovespa.load_universe()["ticker"]))
        mapping = ticker_map(tickers)
    daily = quotes[quotes["ticker"].isin(tickers) & (quotes["close"] > 0)]
    daily = daily.assign(Volume=daily["volume"] / daily["close"]).rename(columns={"close": "Adj Close"})
    monthly = pd.concat(
        [precos_mensais.daily_to_monthly(group, configuracoes.SPLIT_MOVE)
         .rename_axis("date").reset_index().assign(ticker=ticker)
         for ticker, group in daily.groupby("ticker")], ignore_index=True)
    monthly = monthly.merge(mapping, on="ticker", how="inner")
    fund = fundamentos_cvm.build_fundamentals(set(monthly["CNPJ_CIA"]))
    everyone = point_in_time(monthly, fund)
    everyone = everyone[(everyone["date"] >= configuracoes.START) & (everyone["date"] <= end)]
    return everyone, finish_panel(point_in_time(monthly, fund), end, members)


def momentum(panel: pd.DataFrame, months: int = configuracoes.MOMENTUM_MONTHS,
             skip: int = configuracoes.MOMENTUM_SKIP) -> pd.Series:
    """M_t = prod(1 + r) - 1 dos meses t-11 até t-1; vazio se faltar algum mês de calendário."""
    wide = panel.pivot(index="date", columns="ticker", values="retorno")
    wide = wide.reindex(pd.date_range(wide.index.min(), wide.index.max(), freq="ME"))
    window = months - skip
    result = np.expm1(np.log1p(wide).shift(skip).rolling(window, min_periods=window).sum())
    keys = pd.MultiIndex.from_frame(panel[["date", "ticker"]])
    return pd.Series(result.stack().reindex(keys).to_numpy(), index=panel.index)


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
