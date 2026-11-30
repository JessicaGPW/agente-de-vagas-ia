# Arquitetura

Como os agentes conversam entre si e o que cada um pode fazer:

Resumo:

```mermaid
flowchart LR
    REG["REGRAS.md"] -.-> ORQ{{"Orquestrador"}}
    ORQ --> COL["Coletor"] --> SITES["Páginas de vagas (config/empresas.toml)"]
    COL --> DB[("Banco criptografado")]
    DB --> ATS["Analista ATS"] --> DB
    ORQ --> NOT["Notificador"] --> TG["Telegram da pessoa usuária"]
    TG -->|"escolhe a vaga"| APROV[/"Portão de aprovação"/]
    APROV --> CV["Redator de CV"]
    APROV -->|"autorização explícita"| CAND["Candidator"] --> SITES
    ORQ <--> MEM[("Memória em blocos + ADRs")]
```

| Agente        | Faz                                            | Não pode                                            |
| ------------- | ---------------------------------------------- | --------------------------------------------------- |
| Orquestrador  | Agenda e coordena, controla tokens             | Enviar candidatura, ver segredos                    |
| Coletor       | Busca vagas em sites da lista permitida        | Login, enviar formulários, ler perfil               |
| Perfil        | Monta o perfil-mestre cifrado (Etapa 3)        | Acessar o LinkedIn, gravar sem cifrar               |
| Analista ATS  | Nota 0 a 100 e justificativa                   | Acessar internet, inventar dados                    |
| Redator de CV | CV sob medida para vaga escolhida (ADR-0017)   | Rodar sem escolha da pessoa usuária, inventar dados |
| Notificador   | Alertas e resumo diário no Telegram (ADR-0020) | Enviar dados pessoais                               |
| Candidator    | Candidatura com autorização única (24h)        | Agir sem autorização                                |

Segurança em 7 camadas: aprovação humana, rede restrita, isolamento, mínimo privilégio, segredos fora do código, criptografia, logs sem dados pessoais. LinkedIn: só via export oficial, nunca scraping.
