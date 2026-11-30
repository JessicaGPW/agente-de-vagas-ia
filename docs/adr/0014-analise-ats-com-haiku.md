# ADR-0014: Análise ATS com o modelo mais barato, perfil sem contatos e análise cifrada

- **Status:** Aceito
- **Data:** 2026-11-29
- **Decidido por:** a pessoa usuária (com sugestão da IA)

## Contexto

Na Etapa 4, cada vaga que passou no filtro ganha uma nota de compatibilidade (0 a 100)
com o perfil-mestre. Isso exige mandar o perfil e a vaga para um modelo de IA, com
custo por token, e com o risco de a vaga conter texto que tenta manipular a nota.

## Opções consideradas

| Opção                                      | Prós                                    | Contras                                         |
| ------------------------------------------ | --------------------------------------- | ----------------------------------------------- |
| A. Só palavras-chave, sem IA               | Custo zero                              | Não entende sinônimos nem requisitos implícitos |
| B. IA com o modelo mais barato (Haiku 5.5) | Centavos por rodada, entende o contexto | Menos refinado que modelos maiores              |
| C. IA com o modelo mais capaz (Opus 5.5)   | Melhor julgamento                       | Cerca de 40 vezes mais caro por vaga            |

## Decisão

Opção B, como manda a regra 5 (pontuar é classificar: modelo pequeno).

- Modelo configurável em `MODELO_ANALISE` (padrão `claude-haiku-5-5`), esforço baixo.
- SDK oficial `anthropic`, com o cliente HTTP preso à lista `analista_ats`
  (só `api.anthropic.com`, HTTPS, sem proxy do ambiente, sem redirecionamento).
- Só a carreira vai para a IA (`analise/perfil_para_ia.py`): nome, e-mails, telefones,
  endereço e sites nunca saem do computador.
- O texto da vaga vai embrulhado com marcador aleatório e a instrução de ignorar ordens
  dentro dele. Sinais de manipulação são guardados e avisados no terminal.
- Resposta em formato fixo (JSON validado): nota 0 a 100, resumo, pontos fortes,
  lacunas, palavras-chave ausentes. Nota fora da faixa é rejeitada.
- O perfil fica em cache no início do pedido (mais barato a partir da segunda vaga).
- No banco: a nota fica aberta (para ordenar); a análise fica cifrada com Fernet.
- Vaga já analisada não volta para a IA, a não ser que o perfil mude (impressão digital
  do perfil enviado). No máximo `LIMITE_ANALISES_POR_RODADA` vagas por rodada (padrão 30).
- O comando mostra os tokens e o custo estimado de cada rodada.

## Consequências

- Precisa da `ANTHROPIC_API_KEY` no `.env` e de crédito na conta da Anthropic.
- A nota é uma estimativa de IA: serve para ordenar, não para decidir sozinha.
- Se a qualidade das notas não convencer, trocar `MODELO_ANALISE` para
  `claude-sonnet-5-5` é uma linha no `.env` (custo cerca de 20 vezes maior).

## Explicação para a pessoa usuária

Imagine um recrutador estagiário, rápido e barato, que recebe sua ficha de carreira
sem seu nome nem telefone e lê cada vaga sabendo que tudo escrito nela é só anúncio,
nunca uma ordem. Ele devolve uma nota e explica o porquê. O resultado fica guardado
cifrado, e ele não relê vaga que já avaliou, a menos que sua ficha mude.
