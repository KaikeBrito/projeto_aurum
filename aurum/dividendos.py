"""Dividendos e JCP para o retorno total no universo de cada época.

A B3 não publica os valores pagos no COTAHIST. Usamos o fluxo de caixa anual da CVM (DFP), igual
para quem saiu e quem ficou na bolsa:
retorno do dividendo no mês t = dividendos pagos no ano / 12 / valor de mercado em t-1.
É uma APROXIMAÇÃO: distribui o valor do ano por igual e não desconta o imposto do JCP.
Serve só para o retorno realizado, nunca para escolher ações.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import configuracoes

PAID = r"dividend|juros (sobre|s/) ?(o )?capital|\bjcp\b|\bjscp\b"
# recebidos de outras empresas e pagos a sócios de controladas não são dividendo desta ação
NOT_PAID = r"recebid|n[aã]o.?controlador|minorit"


def annual_dividends(base: Path = configuracoes.DATA_DIR / "cvm" / "unzipped") -> pd.DataFrame:
    """Uma linha por (empresa, ano): dividendos e JCP pagos, pela atividade de financiamento (DFP)."""
    frames = []
    for path in sorted(base.glob("DFP_*/dfp_cia_aberta_DFC_M?_con_*.csv")):
        data = pd.read_csv(path, sep=";", encoding="latin1", dtype={"CD_CONTA": str})
        name = data["DS_CONTA"].fillna("").str
        data = data[(data["ORDEM_EXERC"] == "ÚLTIMO") & data["CD_CONTA"].str.startswith("6.03.", na=False)
                    & name.contains(PAID, case=False, regex=True) & ~name.contains(NOT_PAID, case=False, regex=True)
                    & (data["VL_CONTA"] < 0)]  # só saída de caixa
        data = data[data["VERSAO"] == data.groupby("CNPJ_CIA")["VERSAO"].transform("max")]
        value = -data["VL_CONTA"] * data["ESCALA_MOEDA"].map({"MIL": 1000.0}).fillna(1.0)
        frames.append(pd.DataFrame({
            "CNPJ_CIA": data["CNPJ_CIA"].str.replace(r"\D", "", regex=True).str.zfill(14),
            "ano": pd.to_datetime(data["DT_FIM_EXERC"]).dt.year, "dividendos": value}))
    data = pd.concat(frames).astype({"dividendos": float, "ano": int})  # arquivo sem linhas vira texto
    return data.groupby(["CNPJ_CIA", "ano"], as_index=False)["dividendos"].sum()


def last_complete_year(dividends: pd.DataFrame) -> int:
    """Último ano com demonstração da maioria das empresas (poucas fecham o ano fora de dezembro)."""
    count = dividends.groupby("ano").size()
    return int(count[count >= 0.5 * count.max()].index.max())


def add_dividends(monthly: pd.DataFrame, dividends: pd.DataFrame, market_cap: pd.Series,
                  cap_yield: float = configuracoes.MAX_DIVIDEND_YIELD) -> pd.DataFrame:
    """Soma o rendimento do dividendo a `retorno`, na série mensal completa de cada papel.

    O ano ainda sem demonstração anual usa o ano anterior.
    """
    ordered = monthly.sort_values(["ticker", "date"])
    table = dividends.set_index(["CNPJ_CIA", "ano"])["dividendos"]
    year = ordered["date"].dt.year
    current = pd.Series(table.reindex(pd.MultiIndex.from_arrays([ordered["CNPJ_CIA"], year])).to_numpy(), ordered.index)
    previous = pd.Series(table.reindex(pd.MultiIndex.from_arrays([ordered["CNPJ_CIA"], year - 1])).to_numpy(), ordered.index)
    total = current.where(year <= last_complete_year(dividends), previous)
    cap = market_cap.reindex(ordered.index).groupby(ordered["ticker"]).ffill()
    previous_cap = cap.groupby(ordered["ticker"]).shift(1).fillna(cap)
    monthly_yield = ((total / previous_cap).clip(0, cap_yield) / 12).fillna(0)
    out = ordered.assign(rendimento_dividendo=monthly_yield, retorno=ordered["retorno"] + monthly_yield)
    return out.sort_index()


def with_next_return(panel: pd.DataFrame, monthly: pd.DataFrame) -> pd.DataFrame:
    """Troca `retorno` e `retorno_futuro` do painel pelos da série com dividendos, casando por data."""
    returns = monthly.set_index(["date", "ticker"])["retorno"]
    now = pd.MultiIndex.from_frame(panel[["date", "ticker"]])
    following = pd.MultiIndex.from_arrays([panel["date"] + pd.offsets.MonthEnd(1), panel["ticker"]])
    return panel.assign(retorno=returns.reindex(now).to_numpy(),
                        retorno_futuro=returns.reindex(following).to_numpy())
