# ADR-0004: Testes isolados das variáveis de ambiente do computador

- **Status:** Aceito
- **Data:** 2026-11-28
- **Decidido por:** a pessoa usuária (com sugestão da IA)

## Contexto

No Windows da pessoa usuária, `test_valor_vazio_conta_como_nao_configurado` falhou (`assert 80 == 75`). O VS Code carrega o `.env` real como variáveis de ambiente do terminal, e variáveis de ambiente têm prioridade sobre o `.env` que o teste cria. O teste leu `NOTA_ALERTA=80` do computador em vez de `75` do arquivo de teste. No CI passava porque lá não existe `.env`.

O `checar.ps1` também mostrou "Tudo certo." mesmo com o teste falhando: no PowerShell, `$ErrorActionPreference = "Stop"` não vale para programas externos como o Python.

## Opções consideradas

| Opção                                                                   | Prós                                              | Contras                                   |
| ----------------------------------------------------------------------- | ------------------------------------------------- | ----------------------------------------- |
| Pedir para não carregar o `.env` no terminal                            | Nenhum código                                     | Frágil; outro programa pode fazer o mesmo |
| Fixture automática que limpa as variáveis da configuração em todo teste | Teste dá o mesmo resultado em qualquer computador | Nenhum relevante                          |

## Decisão

`tests/conftest.py` com fixture `autouse` que remove as variáveis de todos os campos de `Configuracao` e limpa o cache da configuração. `checar.ps1` confere `$LASTEXITCODE` após cada etapa e sai com código 1 na primeira falha.

## Consequências

- Testes reproduzíveis: o mesmo resultado no Windows, no Linux e no CI.
- Um campo novo em `Configuracao` já fica isolado automaticamente.

## Explicação para a pessoa usuária

O teste fazia uma pergunta ("qual a nota de alerta?") esperando ouvir a resposta do papel que ele mesmo escreveu, mas o seu computador respondeu mais alto com o valor do seu `.env`. Agora, antes de cada teste, a sala fica em silêncio. E o script de checagem deixou de dizer "tudo certo" sem conferir se cada etapa realmente passou.
