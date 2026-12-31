"""Extração: baixa os arquivos complementares (CVM, B3 e Yahoo) sem deixar arquivo pela metade."""
from __future__ import annotations

import logging
import zipfile
from datetime import date
from pathlib import Path

import pandas as pd
import requests

from . import configuracoes

log = logging.getLogger(__name__)

CVM = "https://dados.cvm.gov.br/dados/CIA_ABERTA"
B3 = "https://bvmf.bmfbovespa.com.br/InstDados/SerHist"
NEFIN = "https://nefin.com.br/nefindata/risk-factors/nefin_factors.csv"
FIRST_YEAR = 2011


def sources(today: date | None = None) -> pd.DataFrame:
    """Um arquivo por linha: fonte, endereço, destino e se deve ser baixado de novo mesmo existindo."""
    year = (today or date.today()).year
    rows = [("cadastro", f"{CVM}/CAD/DADOS/cad_cia_aberta.csv", configuracoes.SECTOR_FILE, True)]
    for y in range(FIRST_YEAR, year + 1):
        fresh = y >= year - 1  # a CVM reapresenta o ano atual e o anterior
        rows.append(("fre", f"{CVM}/DOC/FRE/DADOS/fre_cia_aberta_{y}.zip",
                     configuracoes.FRE_DIR / f"fre_cia_aberta_{y}.zip", fresh))
        rows.append(("ipe", f"{CVM}/DOC/IPE/DADOS/ipe_cia_aberta_{y}.zip",
                     configuracoes.IPE_DIR / f"ipe_cia_aberta_{y}.zip", fresh))
        rows.append(("cotahist", f"{B3}/COTAHIST_A{y}.ZIP",
                     configuracoes.COTAHIST_DIR / f"COTAHIST_A{y}.ZIP", y == year))
        rows.append(("fca", f"{CVM}/DOC/FCA/DADOS/fca_cia_aberta_{y}.zip",
                     configuracoes.FCA_DIR / f"fca_cia_aberta_{y}.zip", fresh))
    rows.append(("nefin", NEFIN, configuracoes.NEFIN_FILE, True))
    return pd.DataFrame(rows, columns=["fonte", "url", "destino", "atualizar"])


def download(url: str, target: Path, timeout: int = 300) -> int:
    """Baixa para um arquivo temporário, confere o ZIP e só então substitui o destino."""
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    with requests.get(url, stream=True, timeout=timeout) as response:
        response.raise_for_status()
        with partial.open("wb") as handle:
            for chunk in response.iter_content(1 << 20):
                handle.write(chunk)
    if target.suffix.lower() == ".zip":
        try:
            with zipfile.ZipFile(partial) as archive:
                broken = archive.testzip()
        except zipfile.BadZipFile:
            broken = "arquivo inteiro"
        if broken:
            partial.unlink()
            raise ValueError(f"ZIP corrompido em {url}: {broken}")
    partial.replace(target)
    return target.stat().st_size


def collect(today: date | None = None) -> pd.DataFrame:
    """Baixa o que falta ou precisa de atualização. Falha em um arquivo não interrompe os demais."""
    report = []
    for row in sources(today).itertuples():
        if row.destino.exists() and not row.atualizar:
            status, size = "já existia", row.destino.stat().st_size
        else:
            try:
                status, size = "baixado", download(row.url, row.destino)
            except (requests.RequestException, ValueError) as error:
                log.warning("%s: %s", row.url, error)
                status, size = f"FALHOU ({type(error).__name__})", 0
        report.append({"fonte": row.fonte, "arquivo": row.destino.name, "situacao": status, "mb": size / 1e6})
    return pd.DataFrame(report)


def collect_prices(tickers: list[str] = configuracoes.COMPLEMENTARY_TICKERS,
                   refresh: bool = False) -> pd.DataFrame:
    """Preços ajustados do Yahoo para os papéis que faltaram no download principal."""
    import yfinance as yf

    report = []
    for ticker in tickers:
        target = configuracoes.EXTRA_PRICES_DIR / f"{ticker}.SA.parquet"
        status = "já existia"
        if refresh or not target.exists():
            data = yf.download(f"{ticker}.SA", start=f"{FIRST_YEAR}-01-01", progress=False, auto_adjust=False)
            if data.empty:
                status = "FALHOU (sem preço)"
            else:
                data.columns = data.columns.get_level_values(0)
                target.parent.mkdir(parents=True, exist_ok=True)
                data.rename_axis("date").reset_index().to_parquet(target, index=False)
                status = "baixado"
        report.append({"fonte": "yahoo", "arquivo": target.name, "situacao": status})
    return pd.DataFrame(report)
