"""Score completo: qualidade, valor, momentum e eventos, a partir das tabelas tratadas."""
from __future__ import annotations

import pandas as pd

from . import configuracoes, eventos_ipe, fator_valor, score_qualidade


def add_complete_score(panel: pd.DataFrame, quotes: pd.DataFrame, tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Acrescenta `score_completo` e os blocos. A coluna `score` original não muda.

    Recebe o painel do universo de cada data (os percentis são relativos a quem está nele).
    Só tem nota quem tem os quatro blocos.
    """
    sectors = tables["setores"].set_index("CNPJ_CIA")["grupo"]
    out = panel.assign(setor=panel["CNPJ_CIA"].map(sectors).fillna("outros"))
    quality = score_qualidade.score(out.drop(columns=["score", "nota"], errors="ignore"), group="setor")
    out["qualidade"] = quality["score"]
    out = fator_valor.add_value(out, quotes, tables["acoes"], tables["tesouraria"], group="setor")
    out = eventos_ipe.event_signals(out, tables["eventos"])
    out["score_completo"] = score_qualidade.combine_blocks(out, configuracoes.BLOCKS_COMPLETE)
    return out
