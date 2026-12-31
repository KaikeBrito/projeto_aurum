"""Quanto do retorno é explicado por mercado e fatores conhecidos (NEFIN) e quanto sobra (alfa)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import configuracoes

FACTORS = {"Rm_minus_Rf": "mercado", "SMB": "tamanho", "HML": "valor", "WML": "momentum", "IML": "iliquidez"}


def monthly_factors(path: Path = configuracoes.NEFIN_FILE) -> pd.DataFrame:
    """Fatores diários do NEFIN compostos por mês. O último mês, se incompleto, fica de fora."""
    daily = pd.read_csv(path, parse_dates=["Date"]).set_index("Date")
    columns = [*FACTORS, "Risk_Free"]
    monthly = (1 + daily[columns]).resample("ME").prod() - 1
    last = daily.index.max()
    if last < last + pd.offsets.BMonthEnd(0):
        monthly = monthly.iloc[:-1]
    return monthly.rename(columns=FACTORS)


def regression(returns: pd.Series, factors: pd.DataFrame, excess: bool = True,
               lags: int = configuracoes.NEWEY_WEST_LAGS) -> dict[str, float]:
    """r - rf = alfa + soma(beta_k * f_k) + erro, com erro padrão de Newey-West.

    Com excess=False (carteira comprada e vendida) não se desconta a taxa livre de risco.
    """
    data = pd.concat([returns.rename("r"), factors], axis=1, join="inner").dropna()
    y = (data["r"] - data["Risk_Free"] if excess else data["r"]).to_numpy()
    names = list(FACTORS.values())
    x = np.column_stack([np.ones(len(data)), data[names].to_numpy()])
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    residual = y - x @ beta
    moments = x * residual[:, None]
    meat = moments.T @ moments
    for lag in range(1, lags + 1):
        cross = moments[lag:].T @ moments[:-lag]
        meat += (1 - lag / (lags + 1)) * (cross + cross.T)
    bread = np.linalg.inv(x.T @ x)
    errors = np.sqrt(np.diag(bread @ meat @ bread))
    out = {"alfa ao ano": beta[0] * 12, "t do alfa": beta[0] / errors[0]}
    out.update({name: beta[i + 1] for i, name in enumerate(names)})
    out["R2"] = 1 - residual.var() / y.var()
    out["meses"] = len(data)
    return out
