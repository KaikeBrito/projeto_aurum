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

### Valor e momentum (notebook 08)

Retorno ao ano, mesma base das tabelas acima. Pesos fixados antes de rodar.

| Universo | Estratégia | Até 2020 | 2021 em diante |
|---|---|---:|---:|
| Lista de hoje | Score + momentum | 19,7% | 12,6% |
| Lista de hoje | Score + valor + momentum | 14,6% | 10,7% |
| Lista de hoje | Universo em pesos iguais | 15,5% | 6,9% |
| Da época | Score + momentum | 6,2% | -3,5% |
| Da época | Score + valor + momentum | 4,0% | -6,3% |
| Da época | Universo em pesos iguais | 4,7% | -2,4% |

**Momentum melhora o score; valor não se sustenta até 2020 e ficou de fora.** Nenhuma versão supera o universo com significância estatística (todos os t abaixo de 2).

O número de ações vem do Formulário de Referência: baixe `https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FRE/DADOS/fre_cia_aberta_AAAA.zip` (2011 em diante) para `dados/cvm/fre/`.

### Com dividendos, setor, valor corrigido e eventos (notebook 09)

Universo de cada época, retorno total, ao ano. Regras escritas antes em `docs/pre_registro_rodada_2.md`.

| Estratégia | 2012–2026 | Até 2020 | 2021 em diante |
|---|---:|---:|---:|
| Score original | 5,4% | 6,7% | 3,7% |
| Score + momentum | 7,7% | 10,0% | 4,5% |
| Dentro do setor + momentum | 8,2% | 12,2% | 2,6% |
| Score + valor corrigido + momentum | 6,1% | 8,4% | 2,8% |
| Universo em pesos iguais | 5,7% | 8,0% | 2,3% |
| Ibovespa | 6,5% | 7,0% | 5,9% |

**Nenhuma diferença é distinguível do acaso** (os intervalos de 95% incluem zero). Comparar dentro do setor passou na regra até 2020, mas piorou depois. Eventos da CVM (atividade e recompra) não mostraram sinal. Os dividendos são uma aproximação (4,2% ao ano contra 5,0% do Yahoo).

A prova que falta está em `acompanhamento/carteiras.csv`: carteiras registradas em 31/12/2026 para conferir daqui para a frente.

Arquivos extras de dados.cvm.gov.br: `cad_cia_aberta.csv` em `dados/cvm/cadastro/` e `ipe_cia_aberta_AAAA.zip` em `dados/cvm/ipe/`.

### Score completo (notebook 10)

Qualidade 30%, valor 30%, momentum 30% e recompra 10%, com qualidade e valor comparados dentro do setor. Universo de cada época, com dividendos, ao ano:

| Estratégia | 2012–2026 | Até 2020 | 2021 em diante |
|---|---:|---:|---:|
| Score original | 5,4% | 6,7% | 3,7% |
| Score + momentum | 7,7% | 10,0% | 4,4% |
| Score completo | 6,3% | 9,0% | 2,5% |
| Universo em pesos iguais | 5,7% | 8,0% | 2,3% |
| Ibovespa | 6,5% | 7,0% | 5,9% |

O score completo tem o maior t do IC (3,2), mas rende menos que score + momentum, e nenhuma diferença se distingue do acaso.

**Dados complementares (ETL):** `coleta/10` baixa FRE, IPE, cadastro e COTAHIST; `coleta/11` limpa, valida e grava em `dados/processados/`.

### Cada fator, a estrutura e a atribuição (notebooks 11 a 14)

| Pergunta | Resposta |
|---|---|
| Qual fator funciona sozinho? | Só o momentum passa na regra até 2020, no índice (t = 2,6) e no universo amplo (t = 3,8) |
| A forma de montar a carteira muda? | Quase nada no retorno; o rebalanceamento trimestral com folga reduz o giro de 42% para 8% ao mês |
| E com mais ações? | Com cerca de 137 por mês, o momentum se confirma; 10 nomes perdem para o universo, 25 ficam acima sem significância |
| Há alfa? | Não. Mercado e fatores do NEFIN explicam o retorno (todos os t do alfa abaixo de 1) |

Regras em `docs/pre_registro_rodada_4.md`. Fatores: [NEFIN, FEA-USP](https://nefin.com.br/data/risk-factors/).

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
  fator_valor.py                  valor de mercado e indicadores de preço
  dividendos.py                   retorno total no universo de cada época
  setor.py                        grupo setorial de cada empresa
  eventos_ipe.py                  fatos relevantes e comunicados
  acompanhamento.py               registro das carteiras daqui para a frente
  coleta_dados.py                 baixa FRE, IPE, cadastro e COTAHIST
  etl.py                          limpa, valida e grava os dados tratados
  score_completo.py               qualidade, valor, momentum e eventos
  fatores.py                      cada fator sozinho, por quintis
  universo_amplo.py               todas as ações com liquidez mínima
  atribuicao.py                   regressão contra os fatores do NEFIN
  universo_historico.py           universo de cada época (cotações da B3)
  validacao_estatistica.py        IC, quintis, Sharpe, queda máxima
  backtest_carteira.py            simulação da carteira
notebooks/
  analise/        01 a 14         leia e rode nesta ordem, com as fórmulas
  coleta/         01 a 11         baixam os dados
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
