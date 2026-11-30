# ADR-0003: Controles de segurança garantidos por código e testes

- **Status:** Aceito (o item "bilhete HMAC" foi substituído por ADR-0009: Ed25519)
- **Data:** 2026-11-27
- **Decidido por:** a pessoa usuária (com sugestão da IA)

## Contexto

Regras escritas dependem de alguém lembrar delas. Com dados pessoais, cada camada de segurança precisa ser imposta pelo próprio código.

## Opções consideradas

| Opção                                                   | Prós                                            | Contras                                |
| ------------------------------------------------------- | ----------------------------------------------- | -------------------------------------- |
| Só documentar as regras                                 | Rápido                                          | Fácil de esquecer ou burlar sem querer |
| Controles em código + testes + verificações automáticas | Quebrar uma proteção faz o teste ou o CI falhar | Mais código no início                  |

## Decisão

- Criptografia: Fernet (`cryptography`) com rotação de chaves.
- Logs: filtro global que mascara dados pessoais e tokens.
- Rede: cliente HTTP que só aceita HTTPS e domínios da lista do agente, inclusive após redirecionamentos.
- Ações externas: bilhete HMAC por vaga, com validade e uso único.
- Segredos: `SecretStr`, `.env` com permissão só do usuário, gitleaks no pre-commit e no CI.
- Qualidade: ruff (inclui regras de segurança), mypy estrito, bandit, pip-audit, Dependabot.
- Lista de domínios em TOML (lido pela biblioteca padrão, sem dependência extra).

## Consequências

- Toda nova funcionalidade usa esses blocos em vez de reinventar.
- Mudar uma proteção exige mudar um teste, o que fica visível no pull request.

## Explicação para a pessoa usuária

É como trocar um aviso "feche a porta" por uma porta que fecha sozinha e um alarme que toca se alguém tentar travá-la aberta.
