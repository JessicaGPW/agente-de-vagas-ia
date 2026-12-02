# ADR-0023: Licença MIT

- **Status:** Aceito
- **Data:** 2026-12-02
- **Decidido por:** autora do modelo
- **Substitui:** a licença PolyForm Noncommercial 1.0.0 usada até 2026-12-01

## Contexto

O modelo usava a PolyForm Noncommercial: qualquer pessoa podia usar na própria busca de
emprego, mas não vender nem oferecer como serviço pago. Essa licença não é considerada
open source, e a ideia do modelo é ser copiado, adaptado e melhorado por qualquer pessoa.

## Opções consideradas

| Opção                    | Prós                                                | Contras                                              |
| ------------------------ | --------------------------------------------------- | ---------------------------------------------------- |
| A. PolyForm (como antes) | Ninguém vende o projeto sem combinar                | Não é open source; afasta quem quer contribuir       |
| B. MIT                   | Open source, curta, a mais usada no GitHub          | Qualquer pessoa pode usar até comercialmente         |
| C. Apache 2.0            | Open source, com proteção de patentes               | Texto longo e mais difícil de explicar a leigos      |
| D. GPL 3.0               | Quem distribuir uma versão modificada abre o código | Mais regras; atrapalha quem quer adaptar no trabalho |

## Decisão

**B. MIT.** O texto fica em `LICENSE` (o nome que o GitHub reconhece sozinho).

## Consequências

- Qualquer pessoa pode usar, copiar, modificar e até vender, desde que mantenha o aviso
  de copyright e o texto da licença.
- O projeto passa a aparecer como open source no GitHub.
- Não há garantia: quem usa assume o risco (isso já valia antes).

## Explicação para a pessoa usuária

Antes era como uma receita com "proibido vender". Agora é uma receita aberta: você pode
usar, mudar, compartilhar e até usar no trabalho. A única exigência é manter o nome de
quem escreveu a receita original junto com ela.
