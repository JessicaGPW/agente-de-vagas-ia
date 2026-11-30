# ADR-0016: Imagens Docker fixadas por versão e digest

- **Status:** Aceito
- **Data:** 2026-11-29
- **Decidido por:** a pessoa usuária (com sugestão da IA)

## Contexto

O Docker Desktop (Docker Scout) apontou 2 vulnerabilidades críticas nas imagens do projeto.
Usávamos etiquetas móveis (`postgres:17-alpine`, `python:3.13-slim`). Uma etiqueta móvel tem dois
problemas:

1. O Docker **não baixa de novo** uma etiqueta que já está no computador. Quem baixou
   `postgres:17-alpine` meses atrás continua com a versão velha, com as falhas que já foram corrigidas.
2. A mesma etiqueta pode apontar para outra imagem amanhã, sem ninguém revisar (risco aceito "B"
   da auditoria de 2026-11-28).

## Opções consideradas

| Opção                          | Prós                                             | Contras                                                 |
| ------------------------------ | ------------------------------------------------ | ------------------------------------------------------- |
| A. Manter etiqueta móvel       | Nada a fazer                                     | Versão velha fica no PC; troca silenciosa da imagem     |
| B. Versão exata + digest       | Todo mundo usa a mesma imagem; mudança só por PR | Precisa atualizar (o Dependabot faz isso toda semana)   |
| C. Imagem "distroless"/própria | Menos pacotes, menos falhas                      | Mais trabalho; o PostgreSQL oficial não tem essa versão |

## Decisão

Opção B: `postgres:17.12-alpine3.24@sha256:…` no `docker-compose.yml` e no CI, e
`python:3.13.18-slim-trixie@sha256:…` no `Dockerfile`. O Dependabot (`package-ecosystem: docker`)
já abre um PR por semana quando sai imagem nova, trocando a versão e o digest juntos.
O teste `test_imagens_docker_fixadas_por_digest` impede voltar para etiqueta móvel.

## Consequências

- Ao mudar o `docker-compose.yml`, o Docker baixa a imagem nova no próximo `docker compose up -d`.
- Os dados do banco ficam no volume `dados_banco` e **não se perdem** na troca de imagem
  (a versão principal, 17, é a mesma).
- Falha que o fornecedor ainda não corrigiu continua aparecendo no Scout até sair imagem nova.
  Nesse caso avaliamos se ela é alcançável no nosso uso (banco só em `127.0.0.1`, sem root no app).

- **Alertas que continuam depois da troca (2026-11-29):** o Scout listou 10 CVEs "Alta 7.5"
  (ex.: CVE-2025-61729 e CVE-2025-58187, da biblioteca padrão do Go, partes `crypto/x509`).
  Na imagem do PostgreSQL elas vêm do `gosu` (`/usr/local/bin/gosu`, versão 1.20), um programa
  em Go que só troca de usuário root para `postgres` quando o container liga e depois sai de cena.
  Ele não abre conexões nem lê certificados, então essas falhas não são alcançáveis. Elas
  somem quando o fornecedor publicar um `gosu` recompilado (o Dependabot traz a imagem nova).

## Explicação para a pessoa usuária

A etiqueta (`17-alpine`) é como o nome de um produto na prateleira: o fabricante troca o conteúdo da
caixa e o nome continua igual, e o Docker não vai buscar a caixa nova se você já tem uma em casa. O
digest é como o número de série: identifica exatamente uma imagem. Agora o projeto diz o número de série,
o Docker é obrigado a buscar a versão corrigida, e qualquer troca futura passa por um PR que você vê.
