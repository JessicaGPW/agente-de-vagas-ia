# Conector: plataforma InHire (exemplo: Radix)

> Ler ao mexer na coleta ou investigar erro do coletor. Decisão: ADR-0005.

## Como a Radix entrega as vagas (investigado em 2026-11-28)

```mermaid
sequenceDiagram
    participant C as Coletor
    participant A as api.inhire.app
    C->>A: GET /job-posts/public/pages (X-Tenant: radix)
    A-->>C: jobsPage: jobId, displayName, status, workplaceType, location
    loop só vagas novas, 1s de pausa
        C->>A: GET /job-posts/public/pages/{jobId} (X-Tenant: radix)
        A-->>C: description (HTML), contractType, publishedAt...
    end
```

| Item                     | Valor                                                     |
| ------------------------ | --------------------------------------------------------- |
| Página                   | https://radix.inhire.app/vagas (montada por JavaScript)   |
| API                      | `https://api.inhire.app`, pública, sem login              |
| Cabeçalho obrigatório    | `X-Tenant: radix`                                         |
| Link de uma vaga         | `https://radix.inhire.app/vagas/{jobId}/{slug-do-titulo}` |
| Vagas na investigação    | 89 publicadas                                             |
| `workplaceType`          | `Remote`, `Hybrid`, ... (convertido para `Modalidade`)    |
| Outros campos do detalhe | `contractType` (ex.: CLT), `publishedAt`, `location`      |

## robots.txt (radix.inhire.app)

- `User-agent: *` → `Allow: /` (exceto `/indique-uma-pessoa/`).
- `Content-Signal: search=yes, ai-train=no, use=reference`. Nosso uso é pessoal, sem treinar modelos. `ai-input` não é declarado (nem permite nem proíbe).

## Outras empresas InHire

Basta outro `ConectorInHire("<tenant>", ...)` em `coleta.py`. O tenant é o subdomínio (`<tenant>.inhire.app`).

## Sinais de quebra

- HTTP 4xx/5xx ou `jobsPage` ausente: a InHire mudou a API → reinvestigar no navegador (F12 → Rede → filtrar `job-posts`).
