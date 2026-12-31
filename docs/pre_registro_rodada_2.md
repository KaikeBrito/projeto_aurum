# Regras definidas antes de rodar (31/12/2026)

**Referência:** score + momentum (2/3 e 1/3), no universo de cada época, com dividendos.

**O que será testado**
1. Dividendos: só muda o retorno realizado. Os sinais continuam iguais.
2. Setor: indicadores do score comparados dentro do setor; momentum continua no universo todo.
3. Valor corrigido (lucro e PL do controlador, sem tesouraria), em três blocos iguais.
4. Eventos IPE, cada um como fator isolado:
   - atividade anormal: fatos relevantes e comunicados dos últimos 3 meses contra a média de 24 meses (sem sinal esperado);
   - recompra: anúncio citando recompra nos últimos 6 meses (esperado positivo).

**Quando adotar uma mudança:** somente se, até 2020, no universo de cada época, o retorno anual subir **e** o t do IC
não cair. Um evento IPE só entra se o IC até 2020 tiver |t| >= 2. O período 2021–2026 é só relatado.

**Quando chamar a diferença de real:** intervalo de 95% (bootstrap em blocos de 12 meses) da diferença anual
sem incluir zero. São várias tentativas, então um t perto de 2 sozinho não basta.
