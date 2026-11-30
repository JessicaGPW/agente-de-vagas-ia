# Análise ATS (Etapa 4)

Cada vaga que passou no filtro ganha uma **nota de 0 a 100** de compatibilidade com o
seu perfil-mestre, com resumo, pontos fortes e lacunas. Decisão em
[ADR-0014](adr/0014-analise-ats-com-haiku.md).

```mermaid
flowchart LR
    DB[("Banco: vagas que<br/>passaram no filtro")] --> AN["analisar"]
    PERFIL[("dados\\perfil.enc")] -->|"só a carreira,<br/>sem contatos"| AN
    AN -->|"vaga embrulhada como dado"| IA["api.anthropic.com<br/>(Haiku 5.5)"]
    IA -->|"nota + motivo (JSON)"| AN
    AN -->|"nota aberta,<br/>análise cifrada"| DB
    DB --> LISTA["vagas --detalhes<br/>(da maior nota para a menor)"]
```

## Antes da primeira vez

Escolha **um** caminho:

| Caminho                                                          | O que fazer                                                                                                                             | Observação                                                   |
| ---------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| Anthropic direto                                                 | Crie uma chave em [console.anthropic.com](https://console.anthropic.com) e preencha `ANTHROPIC_API_KEY=` no `.env`                      | Um intermediário a menos                                     |
| OpenRouter ([ADR-0015](adr/0015-openrouter-como-alternativa.md)) | Crie uma chave em [openrouter.ai/keys](https://openrouter.ai/keys) **com limite de crédito** e preencha `OPENROUTER_API_KEY=` no `.env` | Em Settings > Privacy, desligue treino e registro de prompts |

Com as duas chaves, a Anthropic é usada. As chaves nunca vão para o Git. O CV sob medida
([cv.md](cv.md)) usa o mesmo provedor.

## Uso

```powershell
python -m agente_vagas coletar      # busca e filtra as vagas
python -m agente_vagas analisar     # dá a nota das vagas novas
python -m agente_vagas vagas --detalhes
```

### Quando o perfil muda

Ao importar um perfil novo (`perfil importar`), as notas antigas não valem mais. O `vagas`
mostra essas notas com `*` e conta quantas faltam. O `analisar` (e a rotina diária)
reclassifica essas vagas com o perfil novo, até 30 por rodada
(`LIMITE_ANALISES_POR_RODADA`). Se avisar que parou no limite, rode de novo. Enquanto a nota
for do perfil antigo, o `cv` recusa a vaga: primeiro reclassifique, depois gere o CV e se
candidate.

## Custo

| O que             | Valor aproximado                                          |
| ----------------- | --------------------------------------------------------- |
| Modelo padrão     | `claude-haiku-5-5` (US$ 0,10 / 0,50 por milhão de tokens) |
| Por vaga          | cerca de 3 mil tokens, menos de US$ 0,001                 |
| Vaga já analisada | não volta para a IA (custo zero)                          |

O comando mostra os tokens e o custo estimado de cada rodada. Vaga suspeita não vai
para a IA, e vaga com nota abaixo de `NOTA_MINIMA` (padrão 50) não aparece no `vagas`
(ver [vagas-e-historicos.md](vagas-e-historicos.md)).

## Configuração opcional (`.env`)

| Variável                     | Padrão                       | Para quê                                                                          |
| ---------------------------- | ---------------------------- | --------------------------------------------------------------------------------- |
| `MODELO_ANALISE_OPENROUTER`  | `anthropic/claude-haiku-5.5` | Modelo no OpenRouter (só `anthropic/...`); confira o nome em openrouter.ai/models |
| `PROVEDOR_ANALISE`           | `auto`                       | Força `anthropic` ou `openrouter`                                                 |
| `MODELO_ANALISE`             | `claude-haiku-5-5`           | Trocar por `claude-sonnet-5-5` se quiser notas mais refinadas (mais caro)         |
| `LIMITE_ANALISES_POR_RODADA` | `30`                         | Máximo de vagas enviadas à IA por rodada                                          |
| `NOTA_ALERTA`                | `80`                         | A partir dessa nota, a vaga é marcada como "muito boa"                            |
| `NOTA_MINIMA`                | `50`                         | Abaixo dessa nota, a vaga sai do `vagas` e o `cv` recusa                          |
