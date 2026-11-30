# ADR-0005: Coletar vagas da Radix pela API pública da InHire

- **Status:** Aceito
- **Data:** 2026-11-28
- **Decidido por:** a pessoa usuária (com sugestão da IA)

## Contexto

A página de vagas da Radix é montada por JavaScript. Ao abrir no navegador e observar as requisições, vimos que ela busca os dados em `https://api.inhire.app/job-posts/public/pages`, com o cabeçalho `X-Tenant: radix`, sem login. O detalhe de cada vaga vem de `/job-posts/public/pages/{jobId}`.

## Opções consideradas

| Opção                               | Prós                                                                | Contras                                    |
| ----------------------------------- | ------------------------------------------------------------------- | ------------------------------------------ |
| API pública da InHire               | Rápida, dados estruturados, sem navegador, carga mínima no servidor | Pode mudar sem aviso                       |
| Navegador automatizado (Playwright) | Funciona mesmo sem API                                              | Lento, pesado, quebra quando o layout muda |

## Decisão

Usar a API pública com um conector genérico `ConectorInHire(tenant)`, que serve para qualquer empresa da InHire. Regras: só GET, `User-Agent` honesto, 1 segundo de pausa entre requisições, descrição baixada apenas para vagas novas, coleta 1 vez por dia. O Coletor passa a acessar só `api.inhire.app` (lista de domínios).

## Consequências

- Primeira coleta: cerca de 90 requisições (~1,5 min). As seguintes: só a lista mais as vagas novas.
- Se a InHire mudar a API, o conector falha com erro claro; o roteiro de reinvestigação está em `memoria/conectores/inhire.md`.
- O `robots.txt` permite acesso geral e declara `ai-train=no`; não treinamos modelos com os dados.

## Explicação para a pessoa usuária

O site é uma vitrine que, ao abrir, pede as vagas a um "balcão" (a API). Em vez de mandar um robô olhar a vitrine, nós pedimos direto ao balcão, com educação: uma vez por dia, devagar e dizendo quem somos.
