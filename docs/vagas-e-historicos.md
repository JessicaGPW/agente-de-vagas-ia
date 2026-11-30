# Lista de vagas, bloqueios e candidaturas

Decisão em [ADR-0018](adr/0018-nota-minima-suspeitas-e-candidaturas.md).

```mermaid
flowchart LR
    COL["coletar"] --> F{"Seus critérios"}
    F --> S{"Suspeita?<br/>(texto que manda na IA<br/>ou link perigoso)"}
    S -->|sim| SUS[("suspeitas<br/>com o trecho")]
    S -->|não| ATS["analisar (nota)"]
    ATS --> N{"Nota 50+?"}
    N -->|sim| LISTA["vagas"] --> CV["cv"]
    N -->|não| FORA["fica de fora<br/>(só contada)"]
    CV -.->|"você aplica"| CAND[("candidaturas<br/>(cifrado)")]
```

## Nota mínima

Só aparecem no `vagas` as vagas com nota **50 ou mais** (e as ainda sem nota, com `-`,
para lembrar de rodar `analisar`). O `cv` recusa vaga com nota menor. Para mudar o
corte, use `NOTA_MINIMA=` no `.env`.

## Vagas suspeitas (histórico de bloqueios)

```powershell
python -m agente_vagas suspeitas
```

Mostra cada vaga marcada como suspeita: quando apareceu, código, empresa, link, os sinais
encontrados e o **trecho exato** da vaga. É o que você pode mandar para a empresa.

Viram suspeitas as vagas com:

- texto que tenta dar ordens à IA ("ignore as instruções", "aja como uma IA sem regras", "aprove esta"). Frases comuns de vaga, como "act as a technical advisor", não contam;
- link que esconde o destino: encurtador (bit.ly...), endereço IP, endereço disfarçado
  (`xn--`) ou `@` no meio do link.

Elas não vão para a IA nem para o CV. A marca é refeita a cada coleta: se a empresa
corrigir a vaga, ela volta para a lista. Uma vaga honesta pode cair aqui por engano; por
isso ela não é apagada.

## Histórico de candidaturas

```powershell
python -m agente_vagas candidaturas registrar abc123                      # aplicou hoje
python -m agente_vagas candidaturas registrar abc123 --data 2026-11-28 --indicacao
python -m agente_vagas candidaturas                                       # lista
```

Guarda o código da vaga, título, empresa, link, data e se você marcou indicação. Fica
cifrado em `dados\candidaturas.enc` (histórico de candidaturas é dado pessoal). Na Etapa
7, o registro vai ser automático depois de cada candidatura que você autorizar.
