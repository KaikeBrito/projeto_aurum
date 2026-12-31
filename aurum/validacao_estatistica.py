"""Estatísticas de validação de fator e de desempenho de carteira (dados mensais)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from . import configuracoes

MONTHS = 12


def split_periods(data: pd.Series, test_start: str = configuracoes.TEST_START) -> dict[str, pd.Series]:
    """Separa uma série datada em desenvolvimento (antes do corte) e teste (a partir dele)."""
    cut = pd.Timestamp(test_start)
    return {"desenvolvimento": data[data.index < cut], "teste": data[data.index >= cut]}


def information_coefficient(panel: pd.DataFrame, factor: str, target: str = "retorno_futuro",
                            min_names: int = 10) -> pd.Series:
    """IC_t = correlação de Spearman entre o fator em t e o retorno de t a t+1."""
    def one(group: pd.DataFrame) -> float:
        clean = group[[factor, target]].dropna()
        if len(clean) < min_names or clean[factor].nunique() < 2:
            return np.nan
        return stats.spearmanr(clean[factor], clean[target]).statistic

    return panel.groupby("date")[[factor, target]].apply(one).dropna()


def ic_summary(ic: pd.Series) -> dict[str, float]:
    """IC médio, ICIR = média/desvio e t = ICIR * raiz(T). |t| < 2 é compatível com ruído."""
    mean, std, n = ic.mean(), ic.std(), len(ic)
    icir = mean / std if std > 0 else np.nan
    t_stat = icir * np.sqrt(n)
    p_value = 2 * stats.t.sf(abs(t_stat), df=n - 1) if n > 1 else np.nan
    return {"ic_medio": mean, "icir": icir, "t": t_stat, "p_valor": p_value,
            "meses_positivos": float((ic > 0).mean()), "meses": n}


def quantile_returns(panel: pd.DataFrame, factor: str, q: int = 5) -> pd.DataFrame:
    """Retorno médio do mês seguinte por quantil do fator (1 = pior, q = melhor)."""
    clean = panel.dropna(subset=[factor, "retorno_futuro"]).copy()
    pct = clean.groupby("date")[factor].rank(pct=True, method="first")
    clean["quantil"] = np.ceil(pct * q).astype(int)
    return clean.groupby(["date", "quantil"])["retorno_futuro"].mean().unstack()


def performance(returns: pd.Series, benchmark: pd.Series | None = None,
                rf_annual: float = configuracoes.RF_ANNUAL) -> dict[str, float]:
    """Métricas anualizadas a partir de retornos mensais.

    CAGR = (prod(1+r))^(12/T) - 1;  Sharpe = média(r - rf) / desvio(r) * raiz(12);
    Sortino usa só o desvio negativo;  MDD = menor valor de patrimônio/pico - 1.
    Contra o benchmark: beta = cov/var, alfa de Jensen anualizado,
    tracking error = desvio(r - b) * raiz(12) e IR = excesso médio anual / tracking error.
    """
    r = returns.dropna()
    rf = (1 + rf_annual) ** (1 / MONTHS) - 1
    wealth = (1 + r).cumprod()
    excess = r - rf
    downside = np.sqrt((np.minimum(excess, 0) ** 2).mean())
    result = {
        "cagr": wealth.iloc[-1] ** (MONTHS / len(r)) - 1,
        "vol": r.std() * np.sqrt(MONTHS),
        "sharpe": excess.mean() / r.std() * np.sqrt(MONTHS),
        "sortino": excess.mean() / downside * np.sqrt(MONTHS) if downside > 0 else np.nan,
        "max_drawdown": (wealth / np.maximum(wealth.cummax(), 1.0) - 1).min(),
        "meses": len(r),
    }
    if benchmark is not None:
        joined = pd.concat([r, benchmark], axis=1, join="inner").dropna()
        p, b = joined.iloc[:, 0], joined.iloc[:, 1]
        beta = p.cov(b) / b.var()
        active = p - b
        te = active.std() * np.sqrt(MONTHS)
        result.update(
            beta=beta,
            alfa=((p - rf).mean() - beta * (b - rf).mean()) * MONTHS,
            tracking_error=te,
            information_ratio=active.mean() * MONTHS / te if te > 0 else np.nan,
            t_excesso=active.mean() / active.std() * np.sqrt(len(active)) if te > 0 else np.nan,
        )
    return {key: float(value) for key, value in result.items()}


def bootstrap_difference(a: pd.Series, b: pd.Series, block: int = MONTHS, draws: int = 5000,
                         seed: int = 0) -> dict[str, float]:
    """Diferença média anual (a - b) e intervalo de 95% por bootstrap em blocos.

    Sorteia blocos de meses seguidos, para preservar a dependência no tempo.
    Se o intervalo inclui zero, a diferença pode ser acaso.
    """
    d = (a - b).dropna().to_numpy()
    rng = np.random.default_rng(seed)
    blocks = int(np.ceil(len(d) / block))
    starts = rng.integers(0, len(d), size=(draws, blocks))
    sample = d[(starts[..., None] + np.arange(block)) % len(d)].reshape(draws, -1)[:, :len(d)]
    low, high = np.percentile(sample.mean(axis=1) * MONTHS, [2.5, 97.5])
    return {"diferenca_ao_ano": d.mean() * MONTHS, "ic95_min": low, "ic95_max": high}
