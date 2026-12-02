# ADR-0002: Python 3.12 no Windows com VS Code

- **Status:** Aceito (ampliado pelo [ADR-0024](0024-macos-e-linux.md): macOS e Linux)
- **Data:** 2026-11-27
- **Decidido por:** a pessoa usuária

## Contexto

A pessoa usuária vai desenvolver e rodar o projeto no Windows, usando VS Code. O projeto precisa ser seguro e pronto para crescer (mais sites, mais agentes, depois um servidor).

## Opções consideradas

| Opção                                             | Prós                                | Contras                                                      |
| ------------------------------------------------- | ----------------------------------- | ------------------------------------------------------------ |
| Python nativo no Windows + Docker só para o banco | Simples, depuração fácil no VS Code | Diferenças pequenas entre Windows e Linux                    |
| Tudo dentro do WSL/Dev Container                  | Igual ao servidor                   | Mais uma camada para aprender agora                          |
| Node/TypeScript                                   | A pessoa usuária também conhece     | Ecossistema de scraping, PDF e IA mais fraco que o do Python |

## Decisão

Python 3.12 nativo no Windows, com `.venv`, scripts PowerShell e configuração de VS Code no repositório. Docker para o PostgreSQL agora e para os agentes na Etapa 6. O CI roda em **Windows e Linux**, garantindo que funcione nos dois. Estrutura `src/` com pacotes separados por responsabilidade (`seguranca`, `dominio`, `conectores`, `agentes`).

## Consequências

- Setup em um comando (`scripts\configurar.ps1`).
- Arquivos com fim de linha LF (`.gitattributes`) para evitar diferenças falsas entre Windows e Linux.
- Vigiar: caminhos de arquivo (usar sempre `pathlib`).

## Explicação para a pessoa usuária

Você trabalha no Windows do jeito que já conhece, mas o GitHub testa cada mudança também em Linux. Assim, quando o projeto for para um servidor, ele já está provado nos dois mundos.
