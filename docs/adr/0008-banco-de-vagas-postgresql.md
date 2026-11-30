# ADR-0008: Guardar vagas no PostgreSQL com SQLAlchemy e Alembic

- **Status:** Aceito
- **Data:** 2026-11-28
- **Decidido por:** a pessoa usuária (com sugestão da IA)

## Contexto

A coleta funcionava, mas esquecia tudo a cada execução: baixava de novo as ~90 descrições e não sabia quais vagas eram novas.

## Opções consideradas

| Opção                             | Prós                                                    | Contras                                       |
| --------------------------------- | ------------------------------------------------------- | --------------------------------------------- |
| Arquivo JSON                      | Simples                                                 | Não escala, sem consultas, risco de corromper |
| SQLite                            | Sem servidor                                            | Diferente do que vai para servidor            |
| PostgreSQL + SQLAlchemy + Alembic | Já planejado (ADR-0002), robusto, migrações versionadas | Precisa do Docker ligado                      |

## Decisão

PostgreSQL no Docker, acessado via SQLAlchemy 2 (driver psycopg 3). Estrutura versionada com migrações Alembic, aplicadas automaticamente pelo `coletar` ou por `banco atualizar`. Toda leitura/escrita passa por `RepositorioVagas`.

- Vaga nova: insere. Vaga repetida: atualiza e não baixa a descrição de novo (a descrição guardada é usada para refiltrar). Vaga que sumiu do site: `ativa = falso`, sem apagar.
- Sem banco configurado ou fora do ar: o `coletar` avisa e funciona sem gravar.
- Testes do repositório rodam em SQLite e, no CI, também em PostgreSQL real.

## Consequências

- Coletas seguintes fazem só 1 requisição de lista mais as vagas novas.
- Base pronta para as próximas tabelas (perfil cifrado, análises ATS, CVs, autorizações).

## Explicação para a pessoa usuária

Antes o agente tinha memória de peixe: toda manhã via as mesmas vagas como se fossem novas. Agora ele tem um caderno: anota cada vaga, marca as que já conhece e risca as que saíram do site, sem arrancar a página.
