# CV sob medida (Etapa 5)

Para cada vaga que você escolher, o projeto gera o seu CV em **DOCX** (para ajustar no
Word) e **PDF** (pronto para enviar), mais uma lista do que mudou e por quê. Decisão em
[ADR-0017](adr/0017-cv-sob-medida.md).

```mermaid
flowchart LR
    VAGAS["vagas<br/>(mostra o código [c6f868f5])"] -->|"você escolhe"| CV["cv c6f868f5"]
    PERFIL[("dados\\perfil.enc")] -->|"só a carreira,<br/>numerada"| CV
    CV -->|"vaga como dado"| IA["IA (Sonnet 5.5)"]
    IA -->|"números [n] + textos"| CONF{"Conferência:<br/>só o que está no perfil"}
    CONF --> DOC["cvs\\...docx<br/>cvs\\...pdf"]
    CONF --> ALT["cvs\\..._alteracoes.txt"]
    PERFIL -->|"contatos (no computador)"| DOC
```

## Uso

```powershell
python -m agente_vagas vagas            # código entre colchetes = começo do código no link do site
python -m agente_vagas cv abc123        # um CV
python -m agente_vagas cv abc123 d4e5f6 # até 5 de uma vez
```

Os arquivos ficam na pasta `cvs\` do projeto, com a data, a empresa e o cargo no nome.

## O que a IA pode e não pode fazer

| Pode                                                      | Não pode (o programa barra)                                   |
| --------------------------------------------------------- | ------------------------------------------------------------- |
| Escolher quais experiências e projetos mostrar            | Mudar empresa, cargo, datas ou formação (vêm do perfil)       |
| Reescrever os destaques e o resumo com outras palavras    | Pôr competência que não está no perfil (sai do CV)            |
| Usar o termo da vaga quando o perfil mostra a mesma coisa | Pôr número que não está no perfil (a frase sai do CV)         |
| Traduzir para o inglês quando a vaga é em inglês          | Citar tecnologia ou empresa nova sem aviso (vira **CONFIRA**) |

Antes de enviar, abra o `_alteracoes.txt` e olhe cada **CONFIRA**. Se algo estiver errado,
corrija no DOCX ou rode o comando de novo.

## Custo

| O que         | Valor aproximado                                              |
| ------------- | ------------------------------------------------------------- |
| Modelo padrão | `claude-sonnet-5-5` (US$ 2 / 10 por milhão de tokens)         |
| Por CV        | cerca de 6 mil tokens de entrada e 1,5 mil de saída: US$ 0,03 |

## Configuração opcional (`.env`)

| Variável               | Padrão                        | Para quê                                        |
| ---------------------- | ----------------------------- | ----------------------------------------------- |
| `MODELO_CV`            | `claude-sonnet-5-5`           | Modelo pela Anthropic direto                    |
| `MODELO_CV_OPENROUTER` | `anthropic/claude-sonnet-5.5` | Modelo pelo OpenRouter (só `anthropic/...`)     |
| `CV_EMAIL`             | (vazio)                       | E-mail no topo do CV, se o perfil não tiver     |
| `CV_TELEFONE`          | (vazio)                       | Celular no topo do CV, ex.: `+55 21 99999-0000` |
| `PASTA_CVS`            | `cvs` (no projeto)            | Onde gravar os CVs                              |

O provedor (Anthropic ou OpenRouter) é o mesmo da análise ATS: veja
[analise-ats.md](analise-ats.md).

## Layout

Uma coluna, sem tabelas, sem imagens e com títulos comuns (Resumo, Competências,
Experiência, Formação...). É o formato que os sistemas ATS leem com menos erro. O PDF usa
Arial no Windows e no macOS e Liberation Sans ou DejaVu Sans no Linux.
