# Panorama semanal das vagas (pasta-ponte)

Decisão em [ADR-0026](adr/0026-panorama-semanal-pasta-ponte.md).

Uma vez por semana, este comando grava um resumo das vagas **sem nenhum dado pessoal** numa pasta que outro projeto pode ler (a "pasta-ponte"), por exemplo um agente que ajusta o seu perfil ou o seu plano de estudos:

```bash
docker compose up -d banco
python -m agente_vagas panorama --saida "caminho/da/pasta-ponte"
```

A pasta precisa existir. O comando grava só `panorama-vagas.json` e se recusa a gravar dentro de `dados/`, `exports/` ou `cvs/`. Antes, rode `coletar`, `perfil importar` e `analisar` pelo menos uma vez.

```mermaid
flowchart LR
    V[(Vagas ativas,<br/>aprovadas, não suspeitas)] --> L[Lista fixa<br/>config/competencias.toml]
    P[Perfil cifrado] --> L
    C[Candidaturas cifradas] -->|3 ou mais| L
    L --> M[Contagens e nomes da lista]
    M --> VA{Confere o esquema}
    VA -->|ok| A[pasta-ponte/panorama-vagas.json]
    VA -->|fora| X[Não grava e avisa]
```

## O que vai no arquivo

| Campo                   | O que é                                                                                               |
| ----------------------- | ----------------------------------------------------------------------------------------------------- |
| `semana`                | Semana do ano (ex.: `2026-W50`)                                                                       |
| `total_vagas`           | Vagas ativas que passaram no filtro, sem as suspeitas                                                 |
| `senioridade`           | Quantas vagas citam cada nível no título ("Pleno/Sênior" conta nos dois)                              |
| `competencias`          | Em quantas vagas cada competência da lista aparece                                                    |
| `lacunas`               | Competências pedidas que não aparecem no seu perfil, só a contagem                                    |
| `vagas_nota_alta`       | Até 10 vagas com nota a partir de `NOTA_ALERTA`: identificador `v01`, `v02`..., níveis e competências |
| `nota_ats_media`        | Média das notas ATS                                                                                   |
| `candidaturas_agregado` | Contagem de níveis e competências das vagas em que você se candidatou; `null` com menos de 3          |

## O que nunca vai

Texto, título, empresa ou link de vaga; CV; contatos; perfil; datas, status ou mensagens de candidatura; nada do export do LinkedIn. A análise ATS (texto livre) nem é aberta: as lacunas saem da mesma lista fixa aplicada ao texto do perfil.

## Como a lista funciona

`config/competencias.toml` tem o nome de cada competência como aparece nas vagas e os outros jeitos de escrever. A busca é por palavra inteira, sem acento e sem IA (custo zero). A lista publicada é um exemplo de tecnologia, dados e IA: troque, tire ou acrescente o que fizer sentido para a sua área. Nome fora da lista é recusado na hora de gravar.

Se uma competência que você tem aparece como lacuna, provavelmente o seu perfil a escreve de outro jeito (ex.: "GitHub Actions" em vez de "CI/CD"). Acrescente esse jeito na lista dela.
