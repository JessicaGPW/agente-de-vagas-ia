# ADR-0007: Excluir vagas sênior e sugerir novos filtros com aprovação

- **Status:** Aceito
- **Data:** 2026-11-28
- **Decidido por:** a pessoa usuária (pedido) com sugestão da IA (implementação)

## Contexto

A primeira coleta real funcionou no computador da pessoa usuária. Ela pediu: (1) excluir vagas sênior; (2) que o agente, conforme conhecer melhor o perfil, sugira novos filtros de refino.

## Opções consideradas

| Opção                                                              | Prós                                   | Contras                                                              |
| ------------------------------------------------------------------ | -------------------------------------- | -------------------------------------------------------------------- |
| Sênior como termo excluído simples ("senior")                      | Simples                                | Descartaria "Pleno/Sênior", que aceita pleno                         |
| Detectar níveis no título e aceitar se algum nível aceito aparecer | Mantém "Pleno/Sênior"                  | Um pouco mais de código                                              |
| Agente aplica filtros novos sozinho                                | Automático                             | Pode esconder vagas boas sem a pessoa usuária saber; viola a regra 3 |
| Agente sugere, a pessoa usuária aprova                             | Ela no controle, histórico de decisões | Exige um passo dela                                                  |

## Decisão

- **Senioridade:** o título é lido e classificado em júnior, pleno, sênior ou não informado. Passa se tiver ao menos um nível aceito (`junior`, `pleno`, `nao_informado`). "Sênior" e "Sr." sozinhos são descartados; "Pleno/Sênior" passa.
- **Sugestões:** `refinamentos.py` registra sugestões `pendente → aprovada/recusada` em `dados/refinamentos.json` (local, fora do Git, pois revela preferências). Só as aprovadas entram no filtro; recusadas não voltam. Comandos: `refinamentos`, `refinamentos aprovar <n>`, `refinamentos recusar <n>`.
- **Primeiras sugestões (sem IA):** famílias de cargo que costumam exigir mais que pleno (liderança, tech lead, coordenação, gerência, arquitetura, especialista, SME), com exemplos reais. Na Etapa 4 o Analista ATS passa a sugerir também (`origem="ia"`), na mesma estrutura.
- Nova regra 12 em REGRAS.md.

## Consequências

- Nenhum filtro novo vale sem a pessoa usuária ver o motivo e os exemplos.
- O histórico de decisões mostra por que uma vaga deixou de aparecer.

## Explicação para a pessoa usuária

O agente vira um assistente que diz "percebi que vagas de coordenação não combinam com você; quer que eu esconda?". Você responde sim ou não. Ele nunca esconde nada por conta própria, e se você disser não, ele não insiste.
