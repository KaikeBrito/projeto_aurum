"""Cada fator sozinho: qualidade, valor, momentum e baixo risco, medidos por quintis."""
from __future__ import annotations

import pandas as pd

from . import configuracoes, fator_valor, score_qualidade, validacao_estatistica

FACTORS = {"qualidade": "Qualidade", "valor": "Valor", "momentum": "Momentum", "baixo_risco": "Baixo risco"}


def add_factors(panel: pd.DataFrame, quotes: pd.DataFrame, tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Uma coluna por fator, sempre com 'maior é melhor'. O score original não muda."""
    out = fator_valor.add_value(panel, quotes, tables["acoes"], tables["tesouraria"])
    accounting = {m: w for m, w in configuracoes.WEIGHTS.items() if m != "volatilidade"}
    quality = score_qualidade.score(out.drop(columns=["score", "nota"], errors="ignore"),
                                    weights=accounting, min_metrics=2)
    return out.assign(qualidade=quality["score"], baixo_risco=-out["volatilidade"])


def quintiles(panel: pd.DataFrame, factor: str) -> pd.DataFrame:
    """Retorno mensal dos quintis (1 = pior, 5 = melhor), datado no mês em que acontece.

    Como no backtest, ação sem retorno no mês seguinte conta como zero.
    """
    data = panel[panel["date"] < panel["date"].max()]
    data = data.assign(retorno_futuro=data["retorno_futuro"].fillna(0))
    result = validacao_estatistica.quantile_returns(data, factor)
    result.index = result.index + pd.offsets.MonthEnd(1)
    return result


def long_short(panel: pd.DataFrame) -> pd.DataFrame:
    """Melhor quintil menos pior quintil, um por coluna: o retorno do fator sem o do mercado."""
    out = {}
    for name in FACTORS:
        q = quintiles(panel, name)
        out[FACTORS[name]] = q[5] - q[1]
    return pd.DataFrame(out)


def summary(panel: pd.DataFrame, test_start: str = configuracoes.TEST_START) -> pd.DataFrame:
    """Por fator e período: IC, t do IC, retorno ao ano do quintil 1 e 5 e diferença com intervalo de 95%."""
    rows = {}
    for name, label in FACTORS.items():
        q = quintiles(panel, name)
        ic = validacao_estatistica.information_coefficient(panel, name)
        cuts = {"2012–2026": (q, ic)}
        cut = pd.Timestamp(test_start)
        cuts["até 2020"] = (q[q.index < cut], ic[ic.index < cut])
        cuts["2021–2026"] = (q[q.index >= cut], ic[ic.index >= cut])
        for period, (returns, series) in cuts.items():
            stats = validacao_estatistica.ic_summary(series)
            difference = validacao_estatistica.bootstrap_difference(returns[5], returns[1])
            rows[(label, period)] = {
                "IC": stats["ic_medio"], "t do IC": stats["t"],
                "quintil 1 (a.a.)": validacao_estatistica.performance(returns[1])["cagr"],
                "quintil 5 (a.a.)": validacao_estatistica.performance(returns[5])["cagr"],
                "5 - 1 (média a.a.)": difference["diferenca_ao_ano"],
                "ic95 mín": difference["ic95_min"], "ic95 máx": difference["ic95_max"]}
    return pd.DataFrame(rows).T
