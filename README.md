# Aurum

Ranking de qualidade e risco para ações do **Ibovespa**, com validação estatística e backtest mensal. Projeto de estudo: **não é recomendação de investimento**.

## Resultado (03/2012 a 01/2026)

| Carteira | Retorno ao ano | Volatilidade | Sharpe (rf 11%) | Máx. queda |
|---|---:|---:|---:|---:|
| Aurum (10 papéis) | 12,0% | 19,2% | 0,14 | -28% |
| Universo em pesos iguais | 14,5% | 22,2% | 0,25 | -40% |
| Ibovespa | 7,6% | 21,2% | -0,04 | -39% |

**Leitura honesta:** o Aurum supera o índice com menos risco, mas perde para comprar o universo inteiro em pesos iguais. A vantagem sobre o Ibovespa não vem da seleção. O IC do score (0,035; t = 1,96) é um sinal fraco, que não passa na correção para vários testes.

Limitações: a composição do índice é a de hoje (viés de sobrevivência); balanços reapresentados usam os valores da última versão; ALOS3, CXSE3 e VIVA3 estão sem preço.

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
