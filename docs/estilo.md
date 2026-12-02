# Estilo de código

Todo arquivo tem um formatador automático. Ninguém discute espaço, aspas ou quebra de linha: a ferramenta decide.

| Tipo de arquivo                                | Formatador                       | Por quê                                                                       |
| ---------------------------------------------- | -------------------------------- | ----------------------------------------------------------------------------- |
| Python (`.py`)                                 | **ruff format**                  | Prettier não formata Python. O ruff segue o mesmo princípio (estilo "Black"). |
| Markdown, JSON, YAML (docs, configs, CI, etc.) | **Prettier**                     | Padrão de mercado para esses formatos.                                        |
| PowerShell, TOML                               | `.editorconfig` (indentação/fim) | Nenhum dos dois formata esses tipos.                                          |

## Onde roda

```mermaid
flowchart LR
    A[Salvar no VS Code] -->|formata sozinho| B[Commit]
    B -->|pre-commit: prettier + ruff| C[Push]
    C -->|CI: prettier --check + ruff format --check| D[Pull request]
```

## Comandos

```powershell
npx prettier@3.8.1 --write .     # formata Markdown/JSON/YAML
.\.venv\Scripts\python.exe -m ruff format .   # formata Python
.\scripts\checar.ps1             # confere tudo (macOS e Linux: ./scripts/checar.sh)
```

O Prettier precisa do **Node.js** (Windows: `winget install OpenJS.NodeJS.LTS`; macOS: `brew install node`; Ubuntu: `sudo apt install nodejs npm`). O pre-commit instala uma cópia própria, então o commit funciona mesmo sem Node.

Configuração: `.prettierrc.json` (largura 100, como o ruff) e `.prettierignore`.
