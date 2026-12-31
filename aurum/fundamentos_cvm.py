"""Fundamentos a partir dos CSVs da CVM, com data de entrega real e TTM correto."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from . import configuracoes

log = logging.getLogger(__name__)

FLOWS = {"3.01": "receita", "3.05": "ebit", "3.11": "lucro", "ctrl": "lucro_ctrl"}
STOCKS = {
    "1": "ativo", "1.01": "ativo_circ", "1.01.01": "caixa", "2.01": "passivo_circ",
    "2.01.04": "divida_cp", "2.02.01": "divida_lp", "2.03": "pl", "minor": "minoritarios",
}
# Bancos e seguradoras usam outro código para estas contas: identificamos pela descrição.
# código -> (descrição da conta, nível no plano de contas)
BY_NAME = {
    "3.11": (r"^Lucro(/| ou )Preju[ií]zo (L[ií]quido )?Consolidado do Per[ií]odo$", 1),
    "2.03": (r"^Patrim[oô]nio L[ií]quido Consolidado$", 1),
    "ctrl": (r"^Atribu[ií]do (a|aos) S[oó]cios da (Empresa )?Controladora$", 2),
    "minor": (r"^Participa[çc][aã]o dos (Acionistas )?N[aã]o Controladores$", 2),
}
USECOLS = ["CNPJ_CIA", "VERSAO", "ESCALA_MOEDA", "ORDEM_EXERC", "DT_FIM_EXERC", "CD_CONTA", "DS_CONTA", "VL_CONTA"]


def _read(path, codes, flow: bool) -> pd.DataFrame:
    columns = USECOLS + (["DT_INI_EXERC"] if flow else [])
    frame = pd.read_csv(path, sep=";", encoding="latin1", usecols=columns, dtype={"CD_CONTA": str})
    frame = frame[frame["ORDEM_EXERC"] == "ÚLTIMO"].copy()
    for code, (pattern, level) in BY_NAME.items():
        if code in codes:
            named = (frame["CD_CONTA"].str.count(r"\.") == level) & frame["DS_CONTA"].str.match(pattern, case=False, na=False)
            frame.loc[(frame["CD_CONTA"] == code) & ~named, "CD_CONTA"] = "outra"
            frame.loc[named, "CD_CONTA"] = code
    frame = frame[frame["CD_CONTA"].isin(codes)].copy()
    frame["VL_CONTA"] *= np.where(frame["ESCALA_MOEDA"] == "MIL", 1000.0, 1.0)
    return frame


def select_year_to_date(rows: pd.DataFrame) -> pd.DataFrame:
    """Para cada empresa, data e conta: a versão mais recente e o período mais longo.

    O ITR traz o trimestre isolado e o acumulado do ano com o mesmo DT_FIM_EXERC.
    O acumulado é o que começa antes (menor DT_INI_EXERC).
    """
    ordered = rows.sort_values(["VERSAO", "DT_INI_EXERC"], ascending=[False, True])
    return ordered.drop_duplicates(["CNPJ_CIA", "DT_FIM_EXERC", "CD_CONTA"])


def ttm(frame: pd.DataFrame, column: str) -> pd.Series:
    """Últimos 12 meses: TTM_t = YTD_t + Anual(y-1) - YTD(mesmo trimestre de y-1).

    Em dezembro o acumulado já é o ano inteiro. Se faltar o balanço comparável,
    o resultado é NaN (não se inventa valor).
    """
    values = frame.set_index(["CNPJ_CIA", "dt_fim"])[column]
    cnpj, end = frame["CNPJ_CIA"], frame["dt_fim"]
    prior_same = pd.MultiIndex.from_arrays([cnpj, end - pd.DateOffset(years=1) + pd.offsets.MonthEnd(0)])
    prior_year = pd.MultiIndex.from_arrays([cnpj, pd.to_datetime((end.dt.year - 1).astype(str) + "-12-31")])
    annual = values.reindex(prior_year).to_numpy()
    same = values.reindex(prior_same).to_numpy()
    result = np.where(end.dt.month == 12, frame[column], frame[column] + annual - same)
    return pd.Series(result, index=frame.index)


def ttm_available_at(frame: pd.DataFrame) -> pd.Series:
    """Data em que as três peças do TTM já tinham sido entregues (a mais recente delas)."""
    values = frame.set_index(["CNPJ_CIA", "dt_fim"])["disponivel_em"]
    cnpj, end = frame["CNPJ_CIA"], frame["dt_fim"]
    keys = (
        pd.MultiIndex.from_arrays([cnpj, end - pd.DateOffset(years=1) + pd.offsets.MonthEnd(0)]),
        pd.MultiIndex.from_arrays([cnpj, pd.to_datetime((end.dt.year - 1).astype(str) + "-12-31")]),
    )
    dates = [frame["disponivel_em"]]
    for key in keys:
        prior = pd.Series(values.reindex(key).to_numpy(), index=frame.index)
        dates.append(prior.where(end.dt.month != 12))
    return pd.concat(dates, axis=1).max(axis=1)


def safe_divide(num: pd.Series, den: pd.Series) -> pd.Series:
    """Divisão que devolve NaN quando o denominador é zero ou negativo."""
    return num / den.where(den > 0)


def add_ratios(frame: pd.DataFrame) -> pd.DataFrame:
    """Calcula os indicadores. Para financeiras, os que dependem de EBIT e dívida ficam NaN."""
    out = frame.copy()
    gross_debt = out["divida_cp"].fillna(0) + out["divida_lp"].fillna(0)
    out["roe"] = safe_divide(out["lucro_ttm"], out["pl"])
    out["roa"] = safe_divide(out["lucro_ttm"], out["ativo"])
    out["roic"] = safe_divide(out["ebit_ttm"], gross_debt + out["pl"])
    out["margem_ebit"] = safe_divide(out["ebit_ttm"], out["receita_ttm"])
    out["margem_liquida"] = safe_divide(out["lucro_ttm"], out["receita_ttm"])
    out["div_liq_ebit"] = safe_divide(gross_debt - out["caixa"].fillna(0), out["ebit_ttm"])
    out["liquidez_corrente"] = safe_divide(out["ativo_circ"], out["passivo_circ"])
    out["giro_ativo"] = safe_divide(out["receita_ttm"], out["ativo"])
    not_applicable = ["roic", "margem_ebit", "div_liq_ebit", "liquidez_corrente", "giro_ativo"]
    out.loc[out["financeira"], not_applicable] = np.nan
    return out


def _cnpj(series: pd.Series) -> pd.Series:
    return series.astype(str).str.replace(r"\D", "", regex=True).str.zfill(14)


def build_fundamentals(cnpjs: set[str]) -> pd.DataFrame:
    """Uma linha por empresa e trimestre, com `disponivel_em` = data de entrega à CVM."""
    base = configuracoes.DATA_DIR / "cvm" / "unzipped"
    flows, stocks, filed = [], [], []
    for folder in sorted(base.glob("*_*")):
        kind, year = folder.name.split("_")
        prefix = f"{kind.lower()}_cia_aberta"
        dre = folder / f"{prefix}_DRE_con_{year}.csv"
        if not dre.exists():
            continue
        flows.append(_read(dre, FLOWS, flow=True))
        for part in ("BPA", "BPP"):
            stocks.append(_read(folder / f"{prefix}_{part}_con_{year}.csv", STOCKS, flow=False))
        index = pd.read_csv(folder / f"{prefix}_{year}.csv", sep=";", encoding="latin1",
                            usecols=["CNPJ_CIA", "DT_REFER", "DT_RECEB"])
        filed.append(index)

    flow = pd.concat(flows, ignore_index=True)
    stock = pd.concat(stocks, ignore_index=True)
    for frame in (flow, stock):
        frame["CNPJ_CIA"] = _cnpj(frame["CNPJ_CIA"])
    flow, stock = flow[flow["CNPJ_CIA"].isin(cnpjs)], stock[stock["CNPJ_CIA"].isin(cnpjs)]

    financial = flow[(flow["CD_CONTA"] == "3.01")
                     & flow["DS_CONTA"].str.contains("Intermedia|Seguro|Securit", case=False, na=False)]
    flow = select_year_to_date(flow)
    stock = stock.sort_values("VERSAO", ascending=False).drop_duplicates(["CNPJ_CIA", "DT_FIM_EXERC", "CD_CONTA"])

    keys = ["CNPJ_CIA", "DT_FIM_EXERC"]
    wide_flow = flow.pivot_table(index=keys, columns="CD_CONTA", values="VL_CONTA").rename(columns=FLOWS)
    wide_stock = stock.pivot_table(index=keys, columns="CD_CONTA", values="VL_CONTA").rename(columns=STOCKS)
    frame = wide_flow.join(wide_stock, how="inner").reset_index()
    frame["dt_fim"] = pd.to_datetime(frame["DT_FIM_EXERC"])

    # O arquivo da CVM só traz os valores da última versão. Por isso o número só vale a partir
    # da entrega dessa versão: usar a data da primeira entrega seria olhar para o futuro.
    receipts = pd.concat(filed, ignore_index=True)
    receipts["CNPJ_CIA"] = _cnpj(receipts["CNPJ_CIA"])
    receipts["dt_fim"] = pd.to_datetime(receipts["DT_REFER"])
    receipts["disponivel_em"] = pd.to_datetime(receipts["DT_RECEB"])
    latest = receipts.groupby(["CNPJ_CIA", "dt_fim"], as_index=False)["disponivel_em"].max()
    frame = frame.merge(latest, on=["CNPJ_CIA", "dt_fim"], how="inner")

    for column in FLOWS.values():
        frame[f"{column}_ttm"] = ttm(frame, column)
    frame["disponivel_em"] = ttm_available_at(frame)
    frame["financeira"] = frame["CNPJ_CIA"].isin(set(financial["CNPJ_CIA"]))
    log.info("Fundamentos: %d linhas, %d empresas", len(frame), frame["CNPJ_CIA"].nunique())
    return add_ratios(frame)
