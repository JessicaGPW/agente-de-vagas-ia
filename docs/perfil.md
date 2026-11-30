# Perfil-mestre (Etapa 3)

O perfil-mestre é a ficha da sua carreira que os agentes usam para analisar vagas e
escrever CVs. Ele fica **só no seu computador, cifrado**, em `dados\perfil.enc`
(decisão em [ADR-0011](adr/0011-perfil-mestre-cifrado.md)).

```mermaid
flowchart LR
    ZIP["exports\\*.zip<br/>(export do LinkedIn)"] -->|"lido na memória,<br/>só arquivos de carreira"| IMP["perfil importar"]
    GH["api.github.com<br/>(repositórios públicos)"] -->|"sem forks"| IMP
    IMP -->|"Fernet + CHAVE_CRIPTOGRAFIA"| ENC[("dados\\perfil.enc")]
    ENC --> VER["perfil ver<br/>(sem contatos)"]
    ENC -.->|"Etapa 4"| ATS["Analista ATS"]
```

## Como usar

1. Coloque o `.zip` do LinkedIn, sem descompactar, em `exports\`. Se o export vier parcial, salve também o PDF do perfil (no LinkedIn: **Mais > Salvar em PDF**) na mesma pasta ([ADR-0013](adr/0013-perfil-pelo-pdf-do-linkedin.md)).
2. (Opcional) No `.env`, preencha `GITHUB_USUARIO=SeuUsuario`.
3. Rode:

```powershell
python -m agente_vagas perfil importar
python -m agente_vagas perfil ver
```

Opções: `perfil importar caminho\do\arquivo.zip`, `--pdf caminho\do\perfil.pdf`, `--github Usuario` ou `--sem-github`.

O PDF só preenche o que o export não trouxe e é lido por padrões de texto: confira empresas e cargos no `perfil ver`.

## O que é lido do export

| Arquivo do export                            | Vira                              |
| -------------------------------------------- | --------------------------------- |
| `Profile.csv`                                | Nome, título, resumo, local, site |
| `Email Addresses.csv`, `PhoneNumbers.csv`    | Contatos (nunca exibidos)         |
| `Positions.csv`                              | Experiências                      |
| `Education.csv`                              | Formação                          |
| `Skills.csv`                                 | Competências                      |
| `Certifications.csv`, `Courses.csv`          | Certificações e cursos            |
| `Languages.csv`, `Projects.csv`              | Idiomas e projetos                |
| Todo o resto (mensagens, conexões, anúncios) | **Ignorado**                      |

Se algo sair zerado, o `perfil importar` avisa. Rode `python -m agente_vagas perfil diagnosticar`: ele lista só os nomes dos arquivos e das colunas do export, sem nenhum dado seu, e pode ser mostrado à IA.

Para atualizar o perfil, baixe um export novo e rode `perfil importar` de novo.
