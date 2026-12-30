# Metodologia

As fórmulas estão nos notebooks, junto do código que as usa. Aqui ficam as decisões.

## Correções em relação à versão anterior

| Problema | Efeito medido | Correção |
|---|---|---|
| TTM subtraía o ano anterior no 1º trimestre | WEG com R$ 2,6 bi de receita em 2023 (correto: R$ 32,5 bi); 26,7% das linhas com receita negativa | `YTD + anual anterior - YTD do ano anterior` |
| Extrator ignorava `DT_INI_EXERC` | trimestre isolado misturado com acumulado | fica o período mais longo |
| Dias sem negócio com preço repetido pela fonte | TEND3 com preço "parado" de 2011 a 2017, antes de negociar | dia com volume zero é descartado |
| Valor reapresentado com a data da primeira entrega | 18% dos balanços foram reapresentados | o número só vale quando aquela versão foi entregue |
| Mapeamento automático ticker → CNPJ | CYRE3, EZTC3, ISAE4, LWSA3, MULT3 e YDUQ3 recebiam o balanço de outra empresa | tabela `dados/universo/cnpj_por_codigo.csv` |
| Recibos estrangeiros no universo reconstruído | TSLA34 e MELI34 entravam | excluídos |
| `bfill()` nos preços | preço inventado antes da abertura de capital | nada é preenchido para trás |
| União de `M` com `MS` | duas barras por mês | uma barra, no fim do mês |
| Média e desvio de todo o histórico | score usava informação futura | percentil dentro de cada data |
| Papel banido por um salto em qualquer data | 19 de 94 excluídos, usando o futuro | só o dia suspeito é descartado |
| Defasagem fixa de 3 meses | aproximação | data de entrega à CVM (`DT_RECEB`) |
| Ausente virava 50 | empurrava o score para o meio | peso redistribuído |
| Sharpe com taxas diferentes entre notebooks | resultados não comparáveis | uma só função; o Backtrader usava 1% ao ano por padrão |
| Sem benchmark | não dava para julgar | Ibovespa e universo em pesos iguais |
| IBrX-100 | | Ibovespa |

## Decisões

- **Sentimento fora do score.** Só 0,6% das linhas têm notícia, todas a partir de 2022. Volta quando houver cobertura e um IC medido.
- **Bancos e seguradoras** são avaliados por ROE, margem líquida e volatilidade.
- **Um papel por empresa** na carteira (o de maior volume).
- **Pesos** são uma hipótese de partida, não foram otimizados.

## Próximos passos, por ordem

1. Composição histórica do Ibovespa, para remover o viés de sobrevivência.
2. Separar período de teste antes de mexer em pesos ou no tamanho da carteira.
3. Comparar dentro do setor.
4. Fatores de preço (momento 12-1) e de valor (exige número de ações).
5. Baixar de novo os três arquivos de preço vazios.
6. Guardar cada versão dos balanços, para usar o valor conhecido na época.
