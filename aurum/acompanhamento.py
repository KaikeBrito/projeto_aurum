"""Registro das carteiras daqui para a frente: a prova que não dá para ajustar depois.

Cada carteira é gravada uma única vez por data de decisão; o histórico do Git mostra quando.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from . import backtest_carteira, configuracoes


def record(panels: dict[str, pd.DataFrame], path: Path = configuracoes.TRACKING_FILE,
           recorded_on: str | None = None) -> pd.DataFrame:
    """Acrescenta a carteira do último mês de cada estratégia. Não reescreve o que já existe."""
    rows = []
    for name, panel in panels.items():
        decision = panel["date"].max()
        weights = backtest_carteira.target_weights(panel[panel["date"] == decision]).loc[decision]
        rows += [{"decisao": decision.date().isoformat(), "estrategia": name, "ticker": ticker, "peso": weight,
                  "registrado_em": recorded_on or date.today().isoformat()}
                 for ticker, weight in weights[weights > 0].items()]
    new = pd.DataFrame(rows)
    if path.exists():
        old = pd.read_csv(path)
        done = set(zip(old["decisao"], old["estrategia"]))
        new = new[[key not in done for key in zip(new["decisao"], new["estrategia"])]]
        new = pd.concat([old, new], ignore_index=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    new.to_csv(path, index=False)
    return new


def realized(path: Path, returns: pd.DataFrame) -> pd.DataFrame:
    """Retorno bruto do mês seguinte a cada decisão registrada (vazio enquanto o mês não fecha)."""
    held = pd.read_csv(path, parse_dates=["decisao"])
    held["date"] = held["decisao"] + pd.offsets.MonthEnd(1)
    merged = held.merge(returns[["date", "ticker", "retorno"]], on=["date", "ticker"], how="left")
    merged["contribuicao"] = merged["peso"] * merged["retorno"]
    return merged.groupby(["date", "estrategia"])["contribuicao"].sum(min_count=1).unstack()
