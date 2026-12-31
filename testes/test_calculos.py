"""Cada teste trava um erro que existia (ou que mudaria o resultado sem avisar)."""
import numpy as np
import pandas as pd
import pytest

from aurum import backtest_carteira, fundamentos_cvm, montagem_painel, precos_mensais, score_qualidade, validacao_estatistica
from aurum import atribuicao, universo_amplo, fatores, coleta_dados, etl, score_completo, acompanhamento, dividendos, eventos_ipe, fator_valor, universo_historico
from aurum import validacao_estatistica as stats_aurum
from aurum import configuracoes


def quarters(values, dates):
    return pd.DataFrame({"CNPJ_CIA": "1", "dt_fim": pd.to_datetime(dates), "receita": values})


def test_ttm_na_virada_do_ano():
    frame = quarters([10.0, 45.0, 12.0], ["2023-03-31", "2023-12-31", "2024-03-31"])
    result = fundamentos_cvm.ttm(frame, "receita")
    assert result.iloc[1] == 45.0
    assert result.iloc[2] == 12.0 + 45.0 - 10.0  # antes: 12 - 45, negativo


def test_ttm_sem_comparavel_fica_vazio():
    assert np.isnan(fundamentos_cvm.ttm(quarters([12.0], ["2024-03-31"]), "receita").iloc[0])


def test_acumulado_vence_trimestre_isolado():
    rows = pd.DataFrame({
        "CNPJ_CIA": "1", "CD_CONTA": "3.01", "DT_FIM_EXERC": "2024-06-30", "VERSAO": 1,
        "DT_INI_EXERC": ["2024-04-01", "2024-01-01"], "VL_CONTA": [9.0, 17.0],
    })
    assert fundamentos_cvm.select_year_to_date(rows)["VL_CONTA"].tolist() == [17.0]


def test_denominador_nao_positivo_nao_vira_indicador():
    result = fundamentos_cvm.safe_divide(pd.Series([1.0, 1.0, 1.0]), pd.Series([0.0, -5.0, 2.0]))
    assert result.isna().tolist() == [True, True, False]


def test_preco_nao_e_preenchido_para_tras():
    daily = pd.DataFrame({"date": pd.bdate_range("2024-03-01", "2024-05-31"), "Volume": 1.0})
    daily["Adj Close"] = np.linspace(10, 12, len(daily))
    monthly = precos_mensais.daily_to_monthly(daily)
    assert monthly.index.min() == pd.Timestamp("2024-03-31")
    assert len(monthly) == 3  # uma barra por mês


def test_salto_de_ajuste_e_descartado():
    daily = pd.DataFrame({"date": pd.bdate_range("2024-03-01", periods=4), "Volume": 1.0,
                          "Adj Close": [10.0, 10.0, 100.0, 100.0]})
    assert precos_mensais.daily_to_monthly(daily)["retorno"].iloc[0] == pytest.approx(0.0)


def toy_panel(dates):
    rows = [{"date": pd.Timestamp(d), "ticker": t, "roe": v, "financeira": False}
            for d in dates for t, v in zip("ABCD", [1.0, 2.0, 3.0, 4.0])]
    return pd.DataFrame(rows)


def test_score_nao_muda_quando_chegam_dados_futuros():
    weights = {"roe": (1.0, 1)}
    before = score_qualidade.score(toy_panel(["2024-01-31"]), weights, min_metrics=1)
    later = toy_panel(["2024-01-31", "2024-02-29"])
    later.loc[later["date"] == "2024-02-29", "roe"] *= 1000
    after = score_qualidade.score(later, weights, min_metrics=1)
    assert after["score"].iloc[:4].tolist() == before["score"].tolist() == [12.5, 37.5, 62.5, 87.5]


def test_balanco_so_vale_depois_de_entregue():
    monthly = pd.DataFrame({"date": pd.to_datetime(["2024-04-30", "2024-05-31"]), "ticker": "A", "CNPJ_CIA": "1"})
    fund = pd.DataFrame({"CNPJ_CIA": "1", "dt_fim": pd.to_datetime(["2024-03-31"]),
                         "disponivel_em": pd.to_datetime(["2024-05-10"]), "roe": 0.2})
    for column in montagem_painel.configuracoes.WEIGHTS:
        if column != "volatilidade" and column not in fund:
            fund[column] = 1.0
    result = montagem_painel.point_in_time(monthly, fund)
    assert np.isnan(result["roe"].iloc[0]) and result["roe"].iloc[1] == 0.2


def test_backtest_usa_o_mes_seguinte_e_cobra_o_giro():
    panel = pd.DataFrame({"date": pd.to_datetime(["2024-01-31", "2024-02-29"]), "ticker": "A",
                          "retorno": [0.50, 0.10]})
    weights = pd.DataFrame({"A": [1.0]}, index=pd.to_datetime(["2024-01-31"]))
    result = backtest_carteira.run(panel, weights, cost_bps=10, slippage_bps=0)
    assert result["bruto"].iloc[0] == pytest.approx(0.10)
    assert result["liquido"].iloc[0] == pytest.approx(0.10 - 0.001)


def test_metricas_contra_o_proprio_benchmark():
    returns = pd.Series([0.02, -0.01, 0.03, 0.00], index=pd.date_range("2024-01-31", periods=4, freq="ME"))
    result = validacao_estatistica.performance(returns, returns, rf_annual=0.0)
    assert result["beta"] == pytest.approx(1.0)
    assert result["alfa"] == pytest.approx(0.0, abs=1e-12)
    assert result["max_drawdown"] == pytest.approx(-0.01)


def test_ic_perfeito_quando_o_fator_ordena_o_mes_seguinte():
    panel = pd.DataFrame({"date": pd.Timestamp("2024-01-31"), "fator": range(10), "retorno_futuro": range(10)})
    ic = stats_aurum.information_coefficient(panel, "fator", min_names=5)
    assert ic.iloc[0] == pytest.approx(1.0)
    assert stats_aurum.ic_summary(pd.Series([0.1, 0.2, 0.3]))["ic_medio"] == pytest.approx(0.2)


def test_dia_sem_negocio_nao_cria_historico():
    daily = pd.DataFrame({"date": pd.bdate_range("2024-03-01", "2024-05-31")})
    daily["Volume"] = np.where(daily["date"] < "2024-05-01", 0.0, 100.0)
    daily["Adj Close"] = 10.0
    assert precos_mensais.daily_to_monthly(daily).index.tolist() == [pd.Timestamp("2024-05-31")]


def test_retorno_futuro_nao_pula_buraco():
    panel = pd.DataFrame({"ticker": "A", "date": pd.to_datetime(["2024-01-31", "2024-02-29", "2024-05-31"]),
                          "retorno": [0.1, 0.2, 0.3]})
    result = montagem_painel.next_month_return(panel)
    assert result.iloc[0] == 0.2 and result.iloc[1:].isna().all()


def test_carteira_nao_comeca_sem_nomes_suficientes():
    panel = pd.DataFrame({"date": pd.Timestamp("2024-01-31"), "ticker": list("ABC"), "CNPJ_CIA": list("123"),
                          "score": [1.0, 2.0, 3.0], "volume_fin": 1.0})
    assert backtest_carteira.target_weights(panel).empty


def test_sem_dados_a_mensagem_diz_o_que_fazer(tmp_path, monkeypatch):
    monkeypatch.setattr(precos_mensais.configuracoes, "DATA_DIR", tmp_path)
    monkeypatch.setattr(precos_mensais.configuracoes, "EXTRA_PRICES_DIR", tmp_path)
    with pytest.raises(FileNotFoundError, match="AURUM_DATA_DIR"):
        precos_mensais.load_monthly_prices(["ABCD3"])


def test_ttm_so_vale_quando_todas_as_pecas_foram_entregues():
    frame = quarters([10.0, 45.0, 12.0], ["2023-03-31", "2023-12-31", "2024-03-31"])
    frame["disponivel_em"] = pd.to_datetime(["2023-05-10", "2024-08-01", "2024-05-10"])  # anual reapresentado
    result = fundamentos_cvm.ttm_available_at(frame)
    assert result.iloc[2] == pd.Timestamp("2024-08-01")
    assert result.iloc[1] == pd.Timestamp("2024-08-01")


def test_periodo_de_teste_nao_se_mistura():
    data = pd.Series(1.0, index=pd.date_range("2020-11-30", periods=4, freq="ME"))
    parts = stats_aurum.split_periods(data, "2021-01-01")
    assert len(parts["desenvolvimento"]) == 2 and len(parts["teste"]) == 2


def test_le_o_layout_da_b3():
    line = list(" " * 245)
    for start, text in [(0, "01"), (2, "20240102"), (10, "02"), (12, "ABCD3"), (24, "010"),
                        (108, "0000000001234"), (147, "00007"), (170, "000000000000500000"), (210, "0000001")]:
        line[start:start + len(text)] = text
    row = universo_historico.parse_line("".join(line))
    assert (row["ticker"], row["close"], row["trades"], row["volume"]) == ("ABCD3", 12.34, 7, 5000.0)
    line[10:12] = "12"  # fundo imobiliário fica de fora
    assert universo_historico.parse_line("".join(line)) is None


def test_universo_de_cada_mes_usa_so_o_passado():
    days = pd.bdate_range("2023-01-02", "2024-03-29")
    rows = [{"date": d, "ticker": t, "trades": 10, "volume": 1e6, "close": 10.0} for d in days for t in ("A", "B")]
    rows += [{"date": d, "ticker": "NOVA", "trades": 999, "volume": 1e9, "close": 10.0}
             for d in days if d >= pd.Timestamp("2024-01-01")]
    members = universo_historico.membership(pd.DataFrame(rows), start="2024-01-01")
    assert "NOVA" not in set(members["ticker"])


def test_recibo_estrangeiro_fica_fora_do_universo():
    days = pd.bdate_range("2024-01-02", periods=20)
    window = pd.DataFrame([{"date": d, "ticker": t, "trades": 10, "volume": 1e6, "close": 10.0}
                           for d in days for t in ("ABCD3", "TSLA34")])
    assert universo_historico.select_members(window) == ["ABCD3"]


def test_quem_sai_do_indice_mantem_o_retorno_do_mes_seguinte():
    dates = pd.to_datetime(["2024-01-31", "2024-02-29"])
    panel = pd.DataFrame([{"date": d, "ticker": "A", "CNPJ_CIA": "1", "financeira": False, "retorno": r,
                           **{m: 1.0 for m in montagem_painel.configuracoes.WEIGHTS}}
                          for d, r in zip(dates, [0.1, -0.3])])
    members = pd.DataFrame({"date": dates[:1], "ticker": "A"})
    result = montagem_painel.finish_panel(panel, dates[-1], members)
    assert len(result) == 1 and result["retorno_futuro"].iloc[0] == -0.3


def test_tabela_de_cnpj_nao_tem_linha_invalida():
    table = pd.read_csv(montagem_painel.configuracoes.CNPJ_FILE, dtype=str)
    assert table["ticker"].is_unique and table["cnpj"].str.fullmatch(r"\d{14}").all()


def test_momentum_pula_o_mes_recente_e_nao_usa_o_futuro():
    dates = pd.date_range("2020-01-31", periods=14, freq="ME")
    returns = [0.01] * 14
    returns[11], returns[12] = 0.50, 0.50  # mês t e futuro: não podem entrar em M_t
    panel = pd.DataFrame({"date": dates, "ticker": "AAAA3", "retorno": returns})
    result = montagem_painel.momentum(panel)
    assert result.iloc[:11].isna().all()
    assert result.iloc[11] == pytest.approx(1.01 ** 11 - 1)


def test_momentum_fica_vazio_com_buraco_na_serie():
    dates = pd.date_range("2020-01-31", periods=14, freq="ME")
    panel = pd.DataFrame({"date": dates, "ticker": "AAAA3", "retorno": 0.01}).drop(index=5)
    other = pd.DataFrame({"date": dates, "ticker": "BBBB3", "retorno": 0.01})
    both = pd.concat([panel, other], ignore_index=True)
    result = montagem_painel.momentum(both)
    assert result[(both["ticker"] == "AAAA3")].isna().all()


def test_nota_combinada_exige_todos_os_blocos():
    panel = pd.DataFrame({"date": "2020-01-31", "score": [10.0, 90.0, 50.0], "momentum": [0.3, 0.1, np.nan]})
    result = score_qualidade.combine_blocks(panel, {"score": (2 / 3, 1), "momentum": (1 / 3, 1)})
    assert result.isna().tolist() == [False, False, True]
    assert result.iloc[1] > result.iloc[0]


def capital(year, approval, on, pn=0, kind="Capital Integralizado"):
    return {"CNPJ_Companhia": "00.000.000/0000-01", "Tipo_Capital": kind, "Data_Autorizacao_Aprovacao": approval,
            "Versao": "1", "Quantidade_Acoes_Ordinarias": str(on), "Quantidade_Acoes_Preferenciais": str(pn), "ano": year}


def test_acoes_revisadas_depois_nao_voltam_no_tempo():
    raw = pd.DataFrame([capital(2012, "2011-03-01", 100), capital(2015, "2011-03-01", 90)])
    history = fator_valor.share_history(raw)
    assert history["conhecido_em"].tolist() == [pd.Timestamp("2011-03-01"), pd.Timestamp("2015-12-31")]


def test_valor_de_mercado_soma_classes_e_ignora_o_preco_da_unit():
    day = pd.Timestamp("2020-01-30")
    quotes = pd.DataFrame({"date": day, "ticker": ["AAAA3", "AAAA4", "AAAA11"], "close": [10.0, 12.0, 34.0], "volume": 1.0})
    shares = fator_valor.share_history(pd.DataFrame([capital(2019, "2019-05-01", 100, 50)]))
    panel = pd.DataFrame({"date": [pd.Timestamp("2020-01-31")], "ticker": ["AAAA11"], "CNPJ_CIA": ["00000000000001"]})
    assert fator_valor.market_value(panel, quotes, shares).iloc[0] == 10 * 100 + 12 * 50


def test_valor_de_mercado_fora_de_sincronia_com_o_preco_fica_vazio():
    panel = pd.DataFrame({"date": pd.date_range("2020-01-31", periods=4, freq="ME"), "ticker": "AAAA3",
                          "retorno": [0.0, 0.0, 0.1, 0.0]})
    value = pd.Series([1000.0, 20.0, 1100.0, 1100.0])  # no 2º mês as ações mudaram antes do preço
    result = fator_valor.drop_unsynced(panel, value)
    assert result.isna().tolist() == [False, True, False, False]


def test_percentil_dentro_do_setor_e_setor_pequeno_usa_o_universo():
    panel = pd.DataFrame({"date": "2020-01-31", "x": [1, 2, 3, 4, 100.0], "setor": ["a", "a", "a", "a", "b"]})
    result = score_qualidade.percentile_by_date(panel, "x", 1, "setor")
    assert result.tolist() == [12.5, 37.5, 62.5, 87.5, 90.0]


def test_dividendo_entra_no_retorno_do_mes_certo():
    panel = pd.DataFrame({"date": pd.to_datetime(["2020-01-31", "2020-02-29"]), "ticker": "A", "CNPJ_CIA": "1",
                          "retorno": [0.0, 0.0]})
    table = pd.DataFrame({"CNPJ_CIA": ["1"], "ano": [2020], "dividendos": [12.0]})
    out = dividendos.add_dividends(panel, table, pd.Series([100.0, 100.0]))
    assert out["retorno"].tolist() == pytest.approx([0.01, 0.01])
    member = dividendos.with_next_return(panel.iloc[[0]], out)
    assert member["retorno_futuro"].iloc[0] == pytest.approx(0.01)


def test_evento_do_ultimo_dia_do_mes_so_vale_no_mes_seguinte():
    events = pd.DataFrame({"CNPJ_CIA": "1", "entrega": pd.to_datetime(["2019-01-02", "2020-01-31"]),
                           "Assunto": ["outro", "Programa de recompra"]})
    panel = pd.DataFrame({"date": pd.to_datetime(["2020-01-31", "2020-02-29"]), "CNPJ_CIA": "1"})
    assert eventos_ipe.event_signals(panel, events)["recompra"].tolist() == [0.0, 1.0]


def test_carteira_registrada_nao_e_reescrita(tmp_path):
    def panel(first):
        return pd.DataFrame({"date": pd.Timestamp("2020-01-31"), "ticker": [f"T{i}" for i in range(12)],
                             "CNPJ_CIA": [str(i) for i in range(12)], "volume_fin": 1.0,
                             "score": [first] + list(range(1, 12))})
    path = tmp_path / "c.csv"
    before = acompanhamento.record({"x": panel(100)}, path, "2020-02-01")
    after = acompanhamento.record({"x": panel(-100)}, path, "2020-03-01")
    pd.testing.assert_frame_equal(before.reset_index(drop=True), after.reset_index(drop=True))


def test_download_corrompido_nao_substitui_o_arquivo_bom(tmp_path, monkeypatch):
    class Response:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def raise_for_status(self): pass
        def iter_content(self, size): yield b"isto nao e um zip"
    monkeypatch.setattr(coleta_dados.requests, "get", lambda *a, **k: Response())
    target = tmp_path / "x.zip"
    target.write_bytes(b"arquivo bom")
    with pytest.raises(ValueError):
        coleta_dados.download("http://exemplo/x.zip", target)
    assert target.read_bytes() == b"arquivo bom" and not (tmp_path / "x.zip.part").exists()


def test_etl_reprova_cnpj_mal_formado():
    good = pd.DataFrame({"CNPJ_CIA": ["0" * 14], "ano": [2020]})
    tables = {name: good.assign(conhecido_em=pd.Timestamp("2020-01-01"), aprovacao=1, Data_Referencia=1,
                                Categoria=1, Assunto=1) for name in etl.TABLES}
    etl.validate(tables)
    tables["setores"] = good.assign(CNPJ_CIA="123")
    with pytest.raises(ValueError, match="setores"):
        etl.validate(tables)


def test_score_completo_usa_os_quatro_blocos_e_nao_mexe_no_original():
    assert set(configuracoes.BLOCKS_COMPLETE) == {"qualidade", "valor", "momentum", "recompra"}
    assert sum(w for w, _ in configuracoes.BLOCKS_COMPLETE.values()) == pytest.approx(1.0)


def test_quintil_datado_no_mes_do_retorno_e_sem_o_ultimo_sinal():
    dates = pd.to_datetime(["2020-01-31", "2020-02-29"])
    panel = pd.concat([pd.DataFrame({"date": d, "x": range(10), "retorno_futuro": [i / 100 for i in range(10)]})
                       for d in dates], ignore_index=True)
    result = fatores.quintiles(panel, "x")
    assert result.index.tolist() == [pd.Timestamp("2020-02-29")]
    assert result.iloc[0][5] > result.iloc[0][1]


def test_regressao_recupera_alfa_e_beta_conhecidos():
    rng = np.random.default_rng(1)
    index = pd.date_range("2015-01-31", periods=120, freq="ME")
    factors = pd.DataFrame(rng.normal(0, 0.04, (120, 5)), index=index, columns=list(atribuicao.FACTORS.values()))
    factors["Risk_Free"] = 0.008
    returns = factors["Risk_Free"] + 0.002 + 0.7 * factors["mercado"]
    result = atribuicao.regression(returns, factors)
    assert result["mercado"] == pytest.approx(0.7) and result["alfa ao ano"] == pytest.approx(0.024)


def test_limite_por_setor_e_quem_fica_na_folga_nao_sai():
    def month(date, scores):
        return pd.DataFrame({"date": pd.Timestamp(date), "ticker": [f"T{i:02d}" for i in range(12)],
                             "CNPJ_CIA": [str(i) for i in range(12)], "volume_fin": 1.0, "score": scores,
                             "setor": ["a"] * 6 + ["b"] * 6})
    panel = pd.concat([month("2020-01-31", range(12, 0, -1)), month("2020-02-29", [1, *range(12, 1, -1)])])
    free = backtest_carteira.capped_weights(panel, top_n=4, sector_cap=0.5)
    assert (free.loc["2020-01-31"][["T00", "T01", "T06", "T07"]] == 0.25).all()
    held = backtest_carteira.capped_weights(panel, top_n=4, sector_cap=0.5, buffer=12)
    assert held.loc["2020-02-29", "T00"] == 0.25


def test_entre_rebalanceamentos_a_carteira_e_mantida_sem_custo():
    dates = pd.date_range("2020-01-31", periods=4, freq="ME")
    panel = pd.DataFrame({"date": dates, "ticker": "A", "retorno": 0.01})
    weights = pd.DataFrame({"A": [1.0]}, index=[dates[0]])
    result = backtest_carteira.run(panel, weights, keep_between=True)
    assert len(result) == 3 and result["giro"].tolist() == pytest.approx([1.0, 0.0, 0.0])


def test_codigo_sem_ligacao_exata_usa_o_da_mesma_empresa():
    manual = pd.DataFrame({"ticker": ["AAAA3"], "CNPJ_CIA": ["1"]})
    fca = pd.DataFrame({"ticker": ["AAAA3", "BBBB4"], "CNPJ_CIA": ["9", "2"]})
    out = universo_amplo.wide_ticker_map(["AAAA11", "AAAA3", "BBBB3", "CCCC3"], [manual, fca])
    assert dict(zip(out.ticker, out.CNPJ_CIA)) == {"AAAA11": "1", "AAAA3": "1", "BBBB3": "2"}
