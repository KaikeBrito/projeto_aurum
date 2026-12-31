"""Fator valor: quanto de lucro, patrimônio e resultado operacional se compra por real investido.

lucro/preço = lucro 12m / VM;  patrimônio/preço = PL / VM;  EBIT/EV = EBIT 12m / (VM + dívida - caixa)
VM (valor de mercado) = preço ON x ações ON + preço PN x ações PN, preços da B3 sem ajuste.
"""
from __future__ import annotations

import logging
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from . import configuracoes, score_qualidade

log = logging.getLogger(__name__)

CAPITAL_TYPES = ["Capital Integralizado", "Capital Emitido", "Capital Subscrito"]  # ordem de preferência
QUANTITIES = {"Quantidade_Acoes_Ordinarias": "on", "Quantidade_Acoes_Preferenciais": "pn"}
YIELDS = ["lucro_preco", "patrimonio_preco", "ebit_ev"]


def read_fre(folder: Path = configuracoes.FRE_DIR) -> pd.DataFrame:
    """Capital social de todos os Formulários de Referência, com o ano do arquivo."""
    files = sorted(folder.glob("fre_cia_aberta_*.zip"))
    if not files:
        raise FileNotFoundError(f"Nenhum fre_cia_aberta_*.zip em {folder}.")
    frames = []
    for path in files:
        year = int(path.stem.rsplit("_", 1)[1])
        with zipfile.ZipFile(path) as archive, archive.open(f"fre_cia_aberta_capital_social_{year}.csv") as handle:
            frames.append(pd.read_csv(handle, sep=";", encoding="latin1", dtype=str).assign(ano=year))
    return pd.concat(frames, ignore_index=True)


def treasury_ratio(base: Path = configuracoes.DATA_DIR / "cvm" / "unzipped") -> pd.DataFrame:
    """Fração das ações em tesouraria (só existe de 2020 em diante). É uma razão, não depende da escala."""
    files = sorted(base.glob("*/*composicao_capital*.csv"))
    data = pd.concat([pd.read_csv(f, sep=";", encoding="latin1") for f in files], ignore_index=True)
    total = data["QT_ACAO_TOTAL_CAP_INTEGR"]
    ratio = data["QT_ACAO_TOTAL_TESOURO"] / total.where(total > 0)
    out = pd.DataFrame({
        "CNPJ_CIA": data["CNPJ_CIA"].str.replace(r"\D", "", regex=True).str.zfill(14),
        # sem data de entrega neste arquivo: vale 90 dias depois da referência
        "conhecido_em": pd.to_datetime(data["DT_REFER"]) + pd.Timedelta(days=90),
        "tesouraria": ratio,
    })
    return out[out["tesouraria"].between(0, 0.3)].sort_values("conhecido_em").reset_index(drop=True)


def share_history(raw: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por (empresa, data em que passou a ser conhecido, ações ON, ações PN).

    Vale a partir da data de aprovação. Se um formulário posterior mostra outra quantidade para a
    mesma aprovação, o número novo só vale do fim daquele ano (escolha conservadora).
    """
    frame = raw[raw["Tipo_Capital"].isin(CAPITAL_TYPES)].rename(columns=QUANTITIES)
    frame = frame.assign(
        CNPJ_CIA=frame["CNPJ_Companhia"].str.replace(r"\D", "", regex=True).str.zfill(14),
        aprovacao=pd.to_datetime(frame["Data_Autorizacao_Aprovacao"], errors="coerce"),
        ordem=frame["Tipo_Capital"].map({t: i for i, t in enumerate(CAPITAL_TYPES)}),
        versao=pd.to_numeric(frame["Versao"]),
        on=pd.to_numeric(frame["on"]).fillna(0),
        pn=pd.to_numeric(frame["pn"]).fillna(0),
    )
    # datas digitadas errado (ex.: ano 3013) são descartadas: aprovação não passa do ano seguinte ao formulário
    plausible = (frame["aprovacao"] >= "1900-01-01") & (frame["aprovacao"].dt.year <= frame["ano"] + 1)
    frame = frame[plausible & (frame["on"] + frame["pn"] > 0)]
    # um número por aprovação e por ano de formulário: melhor tipo, versão mais nova
    frame = frame.sort_values(["ordem", "versao"], ascending=[True, False])
    frame = frame.drop_duplicates(["CNPJ_CIA", "aprovacao", "ano"]).sort_values(["CNPJ_CIA", "aprovacao", "ano"])
    frame = frame.drop_duplicates(["CNPJ_CIA", "aprovacao", "on", "pn"])
    revised = frame.duplicated(["CNPJ_CIA", "aprovacao"])
    year_end = pd.to_datetime(frame["ano"].astype(str) + "-12-31")
    frame["conhecido_em"] = frame["aprovacao"].where(~revised, year_end.where(year_end > frame["aprovacao"],
                                                                              frame["aprovacao"]))
    return frame[["CNPJ_CIA", "conhecido_em", "aprovacao", "on", "pn"]].reset_index(drop=True)


def class_prices(quotes: pd.DataFrame) -> pd.DataFrame:
    """Último preço de cada mês por empresa (4 letras) e classe: ON (final 3) e PN (4, 5 ou 6)."""
    data = quotes[quotes["ticker"].str.fullmatch(r"[A-Z0-9]{4}[3456]") & (quotes["close"] > 0)]
    data = data.assign(raiz=data["ticker"].str[:4], mes=data["date"] + pd.offsets.MonthEnd(0),
                       classe=data["ticker"].str[4:].map(lambda c: "preco_on" if c == "3" else "preco_pn"))
    data = data.sort_values(["date", "volume"])  # no último pregão, fica a classe PN mais negociada
    prices = data.groupby(["mes", "raiz", "classe"])["close"].last().unstack("classe")
    return prices.reset_index().rename(columns={"mes": "date"})


def market_value(panel: pd.DataFrame, quotes: pd.DataFrame, shares: pd.DataFrame) -> pd.Series:
    """VM de cada linha do painel; classe sem cotação usa o preço da outra."""
    keys = panel[["date", "ticker", "CNPJ_CIA"]].assign(
        raiz=panel["ticker"].str[:4], date=panel["date"].astype("datetime64[ns]"), linha=range(len(panel)))
    history = shares.assign(conhecido_em=shares["conhecido_em"].astype("datetime64[ns]"))
    # aprovação antiga revisada depois não substitui uma aprovação mais nova
    history = history.sort_values(["CNPJ_CIA", "conhecido_em", "aprovacao"])
    history = history[history["aprovacao"] == history.groupby("CNPJ_CIA")["aprovacao"].cummax()]
    merged = pd.merge_asof(keys.sort_values("date"), history.sort_values("conhecido_em"),
                           left_on="date", right_on="conhecido_em", by="CNPJ_CIA", direction="backward")
    prices = class_prices(quotes).assign(date=lambda d: d["date"].astype("datetime64[ns]"))
    merged = merged.merge(prices, on=["date", "raiz"], how="left").sort_values("linha")
    on_price = merged["preco_on"].fillna(merged["preco_pn"])
    pn_price = merged["preco_pn"].fillna(merged["preco_on"])
    value = on_price * merged["on"] + pn_price * merged["pn"]
    return pd.Series(value.to_numpy(), index=panel.index).where(lambda v: v > 0)


def drop_unsynced(panel: pd.DataFrame, value: pd.Series) -> pd.Series:
    """Compara cada mês com o último valor aceito levado adiante pelo retorno. Só olha o passado."""
    out = value.copy()
    for _, rows in panel.sort_values("date").groupby("ticker", sort=False):
        reference, suspects = np.nan, 0
        for index, ret in zip(rows.index, rows["retorno"].fillna(0)):
            expected, current = reference * (1 + ret), value[index]
            if pd.isna(current):
                reference = expected
            elif pd.isna(expected) or abs(np.log(current / expected)) <= configuracoes.CAP_JUMP \
                    or suspects >= configuracoes.CAP_MAX_SUSPECT:
                reference, suspects = current, 0
            else:
                out[index], reference, suspects = np.nan, expected, suspects + 1
    return out


def net_of_treasury(panel: pd.DataFrame, value: pd.Series, treasury: pd.DataFrame) -> pd.Series:
    keys = panel[["date", "CNPJ_CIA"]].assign(date=panel["date"].astype("datetime64[ns]"), linha=range(len(panel)))
    merged = pd.merge_asof(keys.sort_values("date"),
                           treasury.assign(conhecido_em=treasury["conhecido_em"].astype("datetime64[ns]")),
                           left_on="date", right_on="conhecido_em", by="CNPJ_CIA").sort_values("linha")
    return value * (1 - merged["tesouraria"].fillna(0).to_numpy())


def add_value(panel: pd.DataFrame, quotes: pd.DataFrame, shares: pd.DataFrame,
              treasury: pd.DataFrame | None = None, group: str | None = None) -> pd.DataFrame:
    """Acrescenta valor de mercado, os três retornos sobre preço e a coluna `valor` (0 a 100).

    `valor` é a média dos percentis disponíveis na data. Prejuízo fica no fim da fila.
    Banco não tem EBIT/EV. Balanço velho não entra.
    """
    out = panel.copy()
    out["valor_mercado"] = drop_unsynced(out, market_value(out, quotes, shares))
    if treasury is not None:
        out["valor_mercado"] = net_of_treasury(out, out["valor_mercado"], treasury)
    fresh = (out["date"] - out["dt_fim"]).dt.days <= configuracoes.MAX_FILING_AGE_DAYS
    cap = out["valor_mercado"].where(fresh)
    ev = cap + out["divida_cp"].fillna(0) + out["divida_lp"].fillna(0) - out["caixa"].fillna(0)
    # só a parte dos sócios da empresa: o valor de mercado não inclui os minoritários das controladas
    profit = out["lucro_ttm"]
    if "lucro_ctrl_ttm" in out:  # há quem preencha zero na linha do controlador: aí vale o consolidado
        filled = out["lucro_ctrl_ttm"].notna() & (out["lucro_ctrl_ttm"] != 0)
        profit = out["lucro_ctrl_ttm"].where(filled, profit)
    equity = out["pl"] - (out["minoritarios"].fillna(0) if "minoritarios" in out else 0)
    out["lucro_preco"] = profit / cap
    out["patrimonio_preco"] = equity / cap
    out["ebit_ev"] = (out["ebit_ttm"] / ev.where(ev > 0)).where(~out["financeira"].fillna(False).astype(bool))
    parts = pd.DataFrame({y: score_qualidade.percentile_by_date(out, y, group=group) for y in YIELDS})
    out["valor"] = parts.mean(axis=1)
    return out
