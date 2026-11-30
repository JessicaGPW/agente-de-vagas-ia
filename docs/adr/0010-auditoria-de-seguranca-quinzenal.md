# ADR-0010: Auditoria de segurança a cada 15 dias

- **Status:** Proposto (vira Aceito quando a pessoa usuária aprovar o pull request)
- **Data:** 2026-11-28
- **Decidido por:** a pessoa usuária (pedido dela, com sugestão da IA sobre o formato)

## Contexto

A pessoa usuária pediu um ciclo de ataque e correção "até ser impossível quebrar", repetido a cada 15 dias.
Segurança não tem fim: código novo, bibliotecas novas e falhas recém-descobertas aparecem o tempo todo.
Mas também não existe prova de que um sistema é impossível de invadir; prometer isso seria falso (regra 4).

## Opções consideradas

| Opção                                                                | Prós                             | Contras                                                                           |
| -------------------------------------------------------------------- | -------------------------------- | --------------------------------------------------------------------------------- |
| Auditar só quando lembrar                                            | Nada a configurar                | Esquece; falhas novas ficam abertas                                               |
| Ciclo infinito até "zero falhas"                                     | Parece mais seguro               | Não termina nunca; gasta tokens sem ganho real                                    |
| **Auditoria agendada nos dias 1 e 16, com critério de parada claro** | Previsível, barato, deixa rastro | Uma falha pode existir entre duas auditorias (Dependabot e CI cobrem parte disso) |

## Decisão

- Regra 14 na REGRAS.md.
- Tarefa agendada no Claude Code roda nos dias 1 e 16 de cada mês (por volta das 10h15 de Brasília; cron `17 10 1,16 * *` no fuso America/Sao_Paulo), seguindo `docs/auditorias/ROTEIRO.md`.
- Critério de parada: nenhum achado Alto ou Médio em aberto. Baixos ficam registrados com motivo.
- Entrega: relatório em `docs/auditorias/AAAA-MM-DD.md` e pull request para a pessoa usuária revisar. A tarefa nunca faz merge sozinha.

## Consequências

- Custo: uma sessão de IA a cada ~15 dias.
- Se a tarefa agendada for apagada ou falhar, a próxima sessão que ler `estado-atual.md` vê a data atrasada e avisa.

## Explicação para a pessoa usuária

É como a revisão do carro: não garante que ele nunca vai quebrar, mas pega o desgaste antes de virar acidente. Toda revisão deixa uma nota fiscal (o relatório) dizendo o que foi trocado e o que ficou para depois.
