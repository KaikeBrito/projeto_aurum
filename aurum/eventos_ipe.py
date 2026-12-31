"""Fatos relevantes e comunicados ao mercado (CVM IPE). Só entra o que foi entregue antes da data."""
from __future__ import annotations

import csv
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from . import configuracoes

CATEGORIES = ["Fato Relevante", "Comunicado ao Mercado"]
SHORT, LONG, BUYBACK = 3, 24, 6  # meses


def read_ipe(folder: Path = configuracoes.IPE_DIR) -> pd.DataFrame:
    files = sorted(folder.glob("ipe_cia_aberta_*.zip"))
    if not files:
        raise FileNotFoundError(f"Nenhum ipe_cia_aberta_*.zip em {folder}.")
    frames = []
    for path in files:
        with zipfile.ZipFile(path) as archive, archive.open(archive.namelist()[0]) as handle:
            data = pd.read_csv(handle, sep=";", encoding="latin1", dtype=str, quoting=csv.QUOTE_NONE,
                               on_bad_lines="skip", usecols=["CNPJ_Companhia", "Data_Referencia", "Categoria",
                                                             "Assunto", "Data_Entrega"])
        frames.append(data[data["Categoria"].isin(CATEGORIES)])
    data = pd.concat(frames, ignore_index=True)
    data = data.assign(CNPJ_CIA=data["CNPJ_Companhia"].str.replace(r"\D", "", regex=True).str.zfill(14),
                       entrega=pd.to_datetime(data["Data_Entrega"], errors="coerce"))
    # reapresentação não conta duas vezes: fica a primeira entrega
    data = data.dropna(subset=["entrega"]).sort_values("entrega")
    return data.drop_duplicates(["CNPJ_CIA", "Data_Referencia", "Categoria", "Assunto"])


def event_signals(panel: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """Acrescenta `atividade_anormal` e `recompra` (0/1) a cada linha do painel.

    O documento entregue no último dia do mês fica para o mês seguinte (não há horário).
    """
    month = events["entrega"] + pd.Timedelta(days=1) + pd.offsets.MonthEnd(0)
    calendar = pd.date_range(month.min(), panel["date"].max(), freq="ME")

    def monthly(rows: pd.DataFrame, months: pd.Series) -> pd.DataFrame:
        table = rows.assign(mes=months).groupby(["mes", "CNPJ_CIA"]).size().unstack(fill_value=0)
        return table.reindex(index=calendar, columns=panel["CNPJ_CIA"].unique(), fill_value=0)

    total = monthly(events, month)
    buyback = events["Assunto"].fillna("").str.contains("recompra", case=False)
    buys = monthly(events[buyback], month[buyback])
    average = total.rolling(LONG, min_periods=12).mean()
    activity = (total.rolling(SHORT).mean() / average.where(average > 0))
    recent = (buys.rolling(BUYBACK, min_periods=1).sum() > 0).astype(float)
    keys = pd.MultiIndex.from_frame(panel[["date", "CNPJ_CIA"]])
    return panel.assign(atividade_anormal=activity.stack(future_stack=True).reindex(keys).to_numpy(),
                        recompra=np.nan_to_num(recent.stack(future_stack=True).reindex(keys).to_numpy()))
