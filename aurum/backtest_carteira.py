"""Backtest mensal: decide no fim do mês t, ganha o retorno de t+1."""
from __future__ import annotations

import pandas as pd

from . import configuracoes


def target_weights(panel: pd.DataFrame, top_n: int = configuracoes.TOP_N) -> pd.DataFrame:
    """Pesos iguais nos `top_n` maiores scores, no máximo um papel por empresa.

    Entre ON e PN fica o de maior volume financeiro.
    """
    eligible = panel.dropna(subset=["score"])
    # Sem nomes suficientes para montar a carteira, o mês fica de fora.
    eligible = eligible[eligible.groupby("date")["score"].transform("size") >= configuracoes.TOP_N]
    eligible = eligible.sort_values("volume_fin", ascending=False).drop_duplicates(["date", "CNPJ_CIA"])
    chosen = eligible.sort_values("score", ascending=False).groupby("date").head(top_n)
    weights = chosen.assign(peso=1.0).pivot(index="date", columns="ticker", values="peso").sort_index().fillna(0)
    return weights.div(weights.sum(axis=1), axis=0)


def run(panel: pd.DataFrame, weights: pd.DataFrame, cost_bps: float = configuracoes.COST_BPS,
        slippage_bps: float = configuracoes.SLIPPAGE_BPS) -> pd.DataFrame:
    """Retorno líquido = soma(w_t * r_{t+1}) - giro_t * (custo + slippage).

    giro_t = soma |w_t - w_{t-1} já valorizada pelo mês|. O índice é o mês em que o retorno ocorre.
    """
    returns = panel.pivot(index="date", columns="ticker", values="retorno").sort_index()
    calendar = returns.index
    rows, held = [], pd.Series(dtype=float)
    for position, date in enumerate(calendar[:-1]):
        if date not in weights.index:
            continue
        target = weights.loc[date]
        target = target[target > 0]
        names = target.index.union(held.index)
        turnover = (target.reindex(names, fill_value=0) - held.reindex(names, fill_value=0)).abs().sum()
        next_returns = returns.iloc[position + 1].reindex(target.index).fillna(0)
        gross = float((target * next_returns).sum())
        cost = turnover * (cost_bps + slippage_bps) / 1e4
        rows.append({"date": calendar[position + 1], "bruto": gross, "liquido": gross - cost, "giro": turnover})
        held = target * (1 + next_returns) / (1 + gross)
    return pd.DataFrame(rows).set_index("date")
