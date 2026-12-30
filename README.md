# Aurum

Ranking de qualidade e risco para ações do **Ibovespa**, com validação estatística e backtest mensal. Projeto de estudo: **não é recomendação de investimento**.

## Resultado (03/2012 a 12/2026)

| Carteira | Retorno ao ano | Volatilidade | Sharpe (rf 11%) | Máx. queda |
|---|---:|---:|---:|---:|
| Aurum (10 papéis) | 9,4% | 19,1% | 0,02 | -29% |
| Universo em pesos iguais | 11,9% | 21,8% | 0,15 | -36% |
| Ibovespa | 6,5% | 21,1% | -0,09 | -39% |

**Leitura honesta:** estes números **não permitem dizer que o Aurum bate o Ibovespa**. Eles usam a composição de hoje em todo o passado, e medimos que isso infla o retorno em cerca de **7 pontos ao ano** (notebook 06), mais do que a vantagem sobre o índice. Contra o universo inteiro em pesos iguais, o Aurum não ganha no período todo, e o sinal do score é instável:

| Período | Aurum | Universo | Ibovespa | IC do score |
|---|---:|---:|---:|---:|
| Desenvolvimento (até 2020) | 12,1% | 15,5% | 7,0% | 0,022 (t = 1,0) |
| Teste (2021 em diante) | 5,4% | 6,9% | 5,9% | 0,055 (t = 2,4) |

### Sem o viés de sobrevivência

No universo reconstruído de cada época (notebook 07, só preço, sem dividendos):

| Período | Aurum | Universo da época em pesos iguais |
|---|---:|---:|
| Completo | -0,5% | 1,8% |
| Até 2020 | 2,4% | 4,7% |
| 2021 em diante | -4,6% | -2,4% |

**O score não escolhe melhor que comprar o universo.** O IC é 0,028 (t = 1,5): não se distingue de zero. O que ele entrega é queda máxima menor.

Limitações: o backtest do score usa a composição de hoje (viés de sobrevivência, medido no notebook 06); balanços reapresentados só valem a partir da entrega da última versão (o valor original não é usado).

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
  universo_historico.py           universo de cada época (cotações da B3)
  validacao_estatistica.py        IC, quintis, Sharpe, queda máxima
  backtest_carteira.py            simulação da carteira
notebooks/
  analise/        01 a 07         leia e rode nesta ordem, com as fórmulas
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
