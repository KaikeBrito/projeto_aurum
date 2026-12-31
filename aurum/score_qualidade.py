"""Score cross-sectional: cada data é comparada só consigo mesma."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import configuracoes


def percentile_by_date(panel: pd.DataFrame, column: str, direction: int = 1,
                       group: str | None = None) -> pd.Series:
    """Posição percentual (0 a 100) entre as empresas da mesma data.

    s = 100 * (posto - 0,5) / N. Com direction=-1, menor valor recebe nota maior.
    O posto dispensa winsorização: um outlier vale no máximo o primeiro lugar.
    """
    values = panel[column] * direction
    grouped = values.groupby(panel["date"])
    result = 100 * (grouped.rank() - 0.5) / grouped.transform("count")
    if group is None:
        return result
    # dentro do setor; com menos de MIN_SECTOR nomes na data, vale a posição no universo todo
    inside = values.groupby([panel["date"], panel[group]])
    count = inside.transform("count")
    return (100 * (inside.rank() - 0.5) / count).where(count >= configuracoes.MIN_SECTOR, result)


def zscore_by_date(panel: pd.DataFrame, column: str, limit: float = configuracoes.WINSOR) -> pd.Series:
    """z = (x_winsorizado - média da data) / desvio da data."""
    def standardize(values: pd.Series) -> pd.Series:
        clipped = values.clip(values.quantile(limit), values.quantile(1 - limit))
        std = clipped.std()
        return (clipped - clipped.mean()) / std if std > 0 else clipped * 0.0

    return panel.groupby("date")[column].transform(standardize)


def score(panel: pd.DataFrame, weights: dict[str, tuple[float, int]] | None = None,
          min_metrics: int = configuracoes.MIN_METRICS, group: str | None = None) -> pd.DataFrame:
    """Score = soma(peso * percentil) / soma(pesos presentes).

    Métrica ausente não vira 50: o peso é redistribuído entre as que existem.
    Com menos de `min_metrics` métricas, a empresa fica sem score naquela data.
    A nota é o quintil do score dentro da data (A = 20% melhores).
    """
    weights = weights or configuracoes.WEIGHTS
    out = panel.copy()
    parts = pd.DataFrame({m: percentile_by_date(out, m, d, group) for m, (_, d) in weights.items()})
    w = pd.Series({m: weight for m, (weight, _) in weights.items()})
    available = parts.notna()
    total = available.mul(w).sum(axis=1)
    financial = out["financeira"].fillna(False).astype(bool) if "financeira" in out else False
    required = np.where(financial, min(min_metrics, configuracoes.MIN_METRICS_FINANCIAL), min_metrics)
    out["score"] = (parts.fillna(0).mul(w).sum(axis=1) / total).where(available.sum(axis=1) >= required)
    out["n_metricas"] = available.sum(axis=1)
    pct = out.groupby("date")["score"].rank(pct=True)
    out["nota"] = np.select([pct > 0.8, pct > 0.6, pct > 0.4, pct > 0.2, pct > 0],
                            ["A", "B", "C", "D", "E"], default="")
    return out


def combine_blocks(panel: pd.DataFrame, blocks: dict[str, tuple[float, int]]) -> pd.Series:
    """Nota final = soma(peso * percentil do bloco na data).

    Só recebe nota quem tem todos os blocos: sem histórico para o momentum, fica de fora.
    """
    parts = pd.DataFrame({name: percentile_by_date(panel, name, d) for name, (_, d) in blocks.items()})
    weights = pd.Series({name: w for name, (w, _) in blocks.items()})
    return parts.mul(weights).sum(axis=1, min_count=len(blocks)) / weights.sum()
