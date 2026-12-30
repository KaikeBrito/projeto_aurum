# Aurum

Ranking de qualidade e risco para ações do **Ibovespa**, com validação estatística e backtest mensal. Projeto de estudo: **não é recomendação de investimento**.

## Resultado (03/2012 a 01/2026)

| Carteira | Retorno ao ano | Volatilidade | Sharpe (rf 11%) | Máx. queda |
|---|---:|---:|---:|---:|
| Aurum (10 papéis) | 13,1% | 19,2% | 0,19 | -28% |
| Universo em pesos iguais | 14,0% | 21,6% | 0,23 | -38% |
| Ibovespa | 7,6% | 21,2% | -0,04 | -39% |

**Leitura honesta:** o Aurum fica acima do índice com menos risco, mas empata na prática com comprar o universo inteiro em pesos iguais. O sinal do score é instável:

| Período | Aurum | Universo | Ibovespa | IC do score |
|---|---:|---:|---:|---:|
| Desenvolvimento (até 2020) | 14,7% | 16,4% | 7,0% | 0,026 (t = 1,1) |
| Teste (2021 em diante) | 10,3% | 9,9% | 8,6% | 0,061 (t = 2,4) |

Limitações: a composição do índice é a de hoje (viés de sobrevivência); balanços reapresentados só valem a partir da entrega da última versão (o valor original não é usado); ALOS3, CXSE3 e VIVA3 estão sem preço.

## Como funciona

```mermaid
flowchart LR
    B3[Carteira Ibovespa] --> P[Preços mensais]
    CVM[CVM: DRE, balanço, data de entrega] --> F[TTM e indicadores]
    P --> J[Junção ponto no tempo]
    F --> J --> S[Score por data] --> V[IC e quintis] --> BT[Backtest x Ibovespa]
```

```
aurum/                            cálculos (um arquivo por assunto)
  configuracoes.py                pesos, custos, caminhos
  universo_ibovespa.py            quais ações entram
  precos_mensais.py               preço diário vira retorno e volatilidade mensais
  fundamentos_cvm.py              balanços, últimos 12 meses e indicadores
  montagem_painel.py              junta preço e balanço na data certa
  score_qualidade.py              nota de cada ação
  validacao_estatistica.py        IC, quintis, Sharpe, queda máxima
  backtest_carteira.py            simulação da carteira
notebooks/
  analise/        01 a 05         leia e rode nesta ordem, com as fórmulas
  coleta/         01 a 09         baixam os dados
  versao_antiga/  00 a 11         método anterior, só para consulta
dados/
  universo/                       composição do Ibovespa
  cvm/zip/                        balanços originais da CVM
testes/                           um teste para cada erro corrigido
docs/metodologia_e_correcoes.md   decisões e o que mudou
```

## Rodar

```bash
python -m venv .venv && .venv/Scripts/activate
pip install -r requirements.txt          # análise
pip install -r requirements-coleta.txt   # só para baixar dados de novo
pytest
```

Depois abra os notebooks de `notebooks/analise/` em ordem. Os dados ficam em `dados/` (ou no caminho de `AURUM_DATA_DIR`) e vêm dos notebooks de coleta.
