"""Cada teste trava um erro que existia (ou que mudaria o resultado sem avisar)."""
import numpy as np
import pandas as pd
import pytest

from aurum.core import backtest, fundamentals, pipeline, prices, scoring, stats


def quarters(values, dates):
    return pd.DataFrame({"CNPJ_CIA": "1", "dt_fim": pd.to_datetime(dates), "receita": values})


def test_ttm_na_virada_do_ano():
    frame = quarters([10.0, 45.0, 12.0], ["2023-03-31", "2023-12-31", "2024-03-31"])
    result = fundamentals.ttm(frame, "receita")
    assert result.iloc[1] == 45.0
    assert result.iloc[2] == 12.0 + 45.0 - 10.0  # antes: 12 - 45, negativo


def test_ttm_sem_comparavel_fica_vazio():
    assert np.isnan(fundamentals.ttm(quarters([12.0], ["2024-03-31"]), "receita").iloc[0])


def test_acumulado_vence_trimestre_isolado():
    rows = pd.DataFrame({
        "CNPJ_CIA": "1", "CD_CONTA": "3.01", "DT_FIM_EXERC": "2024-06-30", "VERSAO": 1,
        "DT_INI_EXERC": ["2024-04-01", "2024-01-01"], "VL_CONTA": [9.0, 17.0],
    })
    assert fundamentals.select_year_to_date(rows)["VL_CONTA"].tolist() == [17.0]


def test_denominador_nao_positivo_nao_vira_indicador():
    result = fundamentals.safe_divide(pd.Series([1.0, 1.0, 1.0]), pd.Series([0.0, -5.0, 2.0]))
    assert result.isna().tolist() == [True, True, False]


def test_preco_nao_e_preenchido_para_tras():
    daily = pd.DataFrame({"date": pd.bdate_range("2024-03-01", "2024-05-31"), "Volume": 1.0})
    daily["Adj Close"] = np.linspace(10, 12, len(daily))
    monthly = prices.daily_to_monthly(daily)
    assert monthly.index.min() == pd.Timestamp("2024-03-31")
    assert len(monthly) == 3  # uma barra por mês


def test_salto_de_ajuste_e_descartado():
    daily = pd.DataFrame({"date": pd.bdate_range("2024-03-01", periods=4), "Volume": 1.0,
                          "Adj Close": [10.0, 10.0, 100.0, 100.0]})
    assert prices.daily_to_monthly(daily)["retorno"].iloc[0] == pytest.approx(0.0)


def toy_panel(dates):
    rows = [{"date": pd.Timestamp(d), "ticker": t, "roe": v, "financeira": False}
            for d in dates for t, v in zip("ABCD", [1.0, 2.0, 3.0, 4.0])]
    return pd.DataFrame(rows)


def test_score_nao_muda_quando_chegam_dados_futuros():
    weights = {"roe": (1.0, 1)}
    before = scoring.score(toy_panel(["2024-01-31"]), weights, min_metrics=1)
    later = toy_panel(["2024-01-31", "2024-02-29"])
    later.loc[later["date"] == "2024-02-29", "roe"] *= 1000
    after = scoring.score(later, weights, min_metrics=1)
    assert after["score"].iloc[:4].tolist() == before["score"].tolist() == [12.5, 37.5, 62.5, 87.5]


def test_balanco_so_vale_depois_de_entregue():
    monthly = pd.DataFrame({"date": pd.to_datetime(["2024-04-30", "2024-05-31"]), "ticker": "A", "CNPJ_CIA": "1"})
    fund = pd.DataFrame({"CNPJ_CIA": "1", "dt_fim": pd.to_datetime(["2024-03-31"]),
                         "disponivel_em": pd.to_datetime(["2024-05-10"]), "roe": 0.2})
    for column in pipeline.settings.WEIGHTS:
        if column != "volatilidade" and column not in fund:
            fund[column] = 1.0
    result = pipeline.point_in_time(monthly, fund)
    assert np.isnan(result["roe"].iloc[0]) and result["roe"].iloc[1] == 0.2


def test_backtest_usa_o_mes_seguinte_e_cobra_o_giro():
    panel = pd.DataFrame({"date": pd.to_datetime(["2024-01-31", "2024-02-29"]), "ticker": "A",
                          "retorno": [0.50, 0.10]})
    weights = pd.DataFrame({"A": [1.0]}, index=pd.to_datetime(["2024-01-31"]))
    result = backtest.run(panel, weights, cost_bps=10, slippage_bps=0)
    assert result["bruto"].iloc[0] == pytest.approx(0.10)
    assert result["liquido"].iloc[0] == pytest.approx(0.10 - 0.001)


def test_metricas_contra_o_proprio_benchmark():
    returns = pd.Series([0.02, -0.01, 0.03, 0.00], index=pd.date_range("2024-01-31", periods=4, freq="ME"))
    result = stats.performance(returns, returns, rf_annual=0.0)
    assert result["beta"] == pytest.approx(1.0)
    assert result["alfa"] == pytest.approx(0.0, abs=1e-12)
    assert result["max_drawdown"] == pytest.approx(-0.01)
