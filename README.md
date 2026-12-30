# Aurum

Ranking de qualidade e risco para ações do **Ibovespa**, com validação estatística e backtest mensal. Projeto de estudo: **não é recomendação de investimento**.

## Resultado (02/2012 a 01/2026)

| Carteira | Retorno ao ano | Volatilidade | Sharpe (rf 11%) | Máx. queda |
|---|---:|---:|---:|---:|
| Aurum (10 papéis) | 12,4% | 19,1% | 0,16 | -28% |
| Universo em pesos iguais | 14,9% | 21,8% | 0,27 | -39% |
| Ibovespa | 7,8% | 21,2% | -0,03 | -39% |

**Leitura honesta:** o Aurum supera o índice com menos risco, mas perde para comprar o universo inteiro em pesos iguais. A vantagem sobre o Ibovespa não vem da seleção. O IC do score (0,035; t = 2,0) é um sinal fraco, que não passa na correção para vários testes.

Limitações: a composição do índice é a de hoje (viés de sobrevivência); balanços reapresentados usam os valores da última versão; ALOS3, CXSE3 e VIVA3 estão sem preço.

## Como funciona

```mermaid
flowchart LR
    B3[Carteira Ibovespa] --> P[Preços mensais]
    CVM[CVM: DRE, balanço, data de entrega] --> F[TTM e indicadores]
    P --> J[Junção ponto no tempo]
    F --> J --> S[Score por data] --> V[IC e quintis] --> BT[Backtest x Ibovespa]
```

| Pasta | Conteúdo |
|---|---|
| `aurum/core/` | universo, preços, fundamentos, score, estatística, backtest |
| `notebooks/01` a `05` | análise passo a passo, com as fórmulas |
| `notebooks/coleta/` | download de CVM, preços e notícias |
| `notebooks/legado/` | método anterior, só para referência |
| `tests/` | um teste para cada erro corrigido |
| `docs/METODOLOGIA.md` | fórmulas, decisões e o que mudou |

## Rodar

```bash
python -m venv .venv && .venv/Scripts/activate
pip install -r requirements-core.txt
pytest
```

Depois abra os notebooks em ordem. Os dados ficam em `aurum/data/` (ou no caminho de `AURUM_DATA_DIR`) e vêm dos notebooks de coleta.
