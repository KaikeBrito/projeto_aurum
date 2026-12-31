# Análise por fator e estrutura da carteira: regras definidas antes de rodar

Universo de cada época, com dividendos. Até 2020 decide; 2021 em diante é só relatado.
2012–2026 já foi visto várias vezes: nada aqui vale como prova nova.

## 1. Cada fator sozinho
| Fator | Medida |
|---|---|
| Qualidade | indicadores contábeis do score, sem a volatilidade (mínimo de 2 indicadores, para os bancos entrarem) |
| Valor | lucro/preço, patrimônio/preço e EBIT/EV |
| Momentum | retorno de 12 meses sem o último |
| Baixo risco | volatilidade, quanto menor melhor |

Quintis mensais em pesos iguais, sem custos. Um fator "funciona" se o IC até 2020 tiver t >= 2.

## 2. Atribuição
Regressão do excesso de retorno contra os fatores do NEFIN, com erro padrão de Newey-West. Alfa só com |t| >= 2.

## 3. Universo amplo
Ações com liquidez mínima, mesmos fatores e mesmas regras.

## 4 e 5. Estrutura da carteira (sobre score + momentum)
- Referência: 10 ações, mensal.
- Ampla: 25 ações, no máximo 30% por setor, mensal.
- Ampla e lenta: 25 ações, mesmo limite, trimestral, mantendo quem continuar entre as 40 primeiras.
- Um fator por fatia: 25% em cada um dos quatro fatores, 10 ações por fatia.

Uma estrutura substitui a referência só se tiver Sharpe maior até 2020.

## Complemento, escrito antes de rodar os pontos 2 a 5
- **Universo amplo:** ações e units com negócio em 80% dos pregões, mediana diária a partir de R$ 1 milhão e preço
  a partir de R$ 1, nos 12 meses antes de janeiro, maio e setembro. Um código por empresa (o mais negociado).
- **Custos no universo amplo:** 5 bps de corretagem e 25 bps de impacto (no Ibovespa são 10).
- **Atribuição:** retornos mensais, fatores do NEFIN ponderados por valor, defasagem de 6 meses no Newey-West.
