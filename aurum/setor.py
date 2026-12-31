"""Setor de cada empresa, do cadastro da CVM (classificação ATUAL, aplicada a todo o histórico)."""
from __future__ import annotations

import pandas as pd

from . import configuracoes

GROUPS = {
    "financeiro": "Banco|Segurad|Intermedia|Bolsas|Arrendamento|Crédito|Factoring|Securitiza",
    "utilidades": "Energia|Saneamento",
    "materias_primas": "Extração|Metalurgia|Petróleo|Papel|Petroquímicos|Agricultura|Reflorestamento|Pesca",
    "consumo": "Comércio|Têxtil|Alimentos|Bebidas|Brinquedos|Hospedagem|Educação|Médicos|médicos|Farmacêutico",
    "construcao": "Construção",
    "industria_e_servicos": "Máquinas|Transporte|Telecom|Comunicação|Embalagens|Industriais|Gráficas|Serviços",
}


def load_sectors(path=configuracoes.SECTOR_FILE) -> pd.Series:
    """CNPJ -> grupo setorial."""
    data = pd.read_csv(path, sep=";", encoding="latin1", usecols=["CNPJ_CIA", "SETOR_ATIV"]).dropna()
    group = pd.Series("outros", index=data.index)
    for name, pattern in reversed(list(GROUPS.items())):
        group[data["SETOR_ATIV"].str.contains(pattern, regex=True)] = name
    data = data.assign(grupo=group, CNPJ_CIA=data["CNPJ_CIA"].str.replace(r"\D", "", regex=True).str.zfill(14))
    return data.drop_duplicates("CNPJ_CIA", keep="last").set_index("CNPJ_CIA")["grupo"]
