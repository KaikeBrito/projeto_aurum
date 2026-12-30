# Aurum

Ranking de qualidade e risco para ações do **Ibovespa**, com validação estatística e backtest mensal. Projeto de estudo: **não é recomendação de investimento**.

## Resultado (03/2012 a 01/2026)

| Carteira | Retorno ao ano | Volatilidade | Sharpe (rf 11%) | Máx. queda |
|---|---:|---:|---:|---:|
| Aurum (10 papéis) | 12,4% | 19,3% | 0,16 | -28% |
| Universo em pesos iguais | 13,8% | 21,8% | 0,23 | -38% |
| Ibovespa | 7,6% | 21,2% | -0,04 | -39% |

**Leitura honesta:** estes números **não permitem dizer que o Aurum bate o Ibovespa**. Eles usam a composição de hoje em todo o passado, e medimos que isso infla o retorno em cerca de **7 pontos ao ano** (notebook 06), mais do que a vantagem sobre o índice. Contra o universo inteiro em pesos iguais, o Aurum não ganha no período todo, e o sinal do score é instável:

| Período | Aurum | Universo | Ibovespa | IC do score |
|---|---:|---:|---:|---:|
| Desenvolvimento (até 2020) | 13,1% | 16,1% | 7,0% | 0,027 (t = 1,1) |
| Teste (2021 em diante) | 11,2% | 10,0% | 8,6% | 0,063 (t = 2,6) |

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
  analise/        01 a 06         leia e rode nesta ordem, com as fórmulas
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
