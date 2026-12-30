"""Universo de ações: carteira teórica do Ibovespa publicada pela B3."""
from __future__ import annotations

import base64
import json
import urllib.request

import pandas as pd

from . import configuracoes

B3_URL = "https://sistemaswebb3-listados.b3.com.br/indexProxy/indexCall/GetPortfolioDay/"


def fetch_ibovespa() -> pd.DataFrame:
    """Baixa a composição do dia: ticker, nome e participação (%) no índice."""
    query = {"language": "pt-br", "pageNumber": 1, "pageSize": 150, "index": "IBOV", "segment": "1"}
    url = B3_URL + base64.b64encode(json.dumps(query).encode()).decode()
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    frame = pd.DataFrame(payload["results"])
    return pd.DataFrame(
        {
            "ticker": frame["cod"],
            "nome": frame["asset"].str.strip(),
            "peso_ibov": frame["part"].str.replace(",", ".").astype(float),
            "data_carteira": payload["header"]["date"],
        }
    )


def load_universe() -> pd.DataFrame:
    """Lê a composição salva; baixa e salva na primeira vez."""
    if not configuracoes.UNIVERSE_FILE.exists():
        configuracoes.UNIVERSE_FILE.parent.mkdir(parents=True, exist_ok=True)
        fetch_ibovespa().to_csv(configuracoes.UNIVERSE_FILE, index=False)
    return pd.read_csv(configuracoes.UNIVERSE_FILE)
