# ADR-0024: macOS e Linux com os mesmos atalhos do Windows

- **Status:** Aceito
- **Data:** 2026-12-02
- **Decidido por:** autora do modelo (plano do pacote B), com sugestão da IA
- **Amplia:** [ADR-0002](0002-python-windows-vscode.md) (que continua valendo para o Windows)

## Contexto

O ADR-0002 escolheu Windows com VS Code, e o código já rodava no Linux (o CI testava os dois). Mas quem usava macOS ou Linux tinha um passo a passo manual: criar o `.venv`, gerar as chaves, copiar a chave privada para o `.env.portao` e proteger os arquivos à mão. Era fácil errar e deixar o `.env` legível por outros usuários. No macOS, o PDF do CV ainda caía na fonte básica (sem alguns acentos), porque o projeto só procurava a Arial no caminho do Windows. E nada testava o macOS.

## Opções consideradas

| Opção                                                   | Prós                                                                                            | Contras                                                                            |
| ------------------------------------------------------- | ----------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| Manter o passo a passo manual no README                 | Nada novo para manter                                                                           | Fácil de errar; o `.env` podia ficar aberto                                        |
| Um script em Python que serve aos três sistemas         | Um arquivo só                                                                                   | Precisa de um Python antes de existir o `.venv`; muda o fluxo que o Windows já usa |
| **Scripts `.sh` equivalentes aos `.ps1` + macOS no CI** | Mesmo fluxo nos três sistemas; cada script usa a ferramenta nativa (`chmod`, `launchd`, `cron`) | Dois scripts para cada tarefa: precisam andar juntos                               |

## Decisão

1. Cada script `.ps1` ganha um `.sh` com o mesmo nome e o mesmo comportamento: `configurar`, `checar`, `agendar-rotina` e `rodar-rotina`. O `configurar.sh` usa `umask 077` e `chmod 600/700` no lugar do `icacls`.
2. O `agendar-rotina.sh` usa o agendador nativo: `launchd` no macOS (roda ao acordar, se o Mac estava dormindo) e `cron` no Linux. O timer do `systemd` fica documentado como opção avançada.
3. O CV procura a Arial também em `/System/Library/Fonts/Supplemental/` (macOS).
4. O CI roda em **Windows, macOS e Linux**, executa o `configurar.sh` de verdade no macOS e no Linux (conferindo as permissões 600/700) e passa o `shellcheck` nos scripts.
5. O `docs/guia-windows.md` vira `docs/guia-instalacao.md`, com os três sistemas e alternativas de editor (VS Code, Cursor, PyCharm ou só o Terminal) e de Docker (Docker Desktop, OrbStack, Docker Engine).

## Consequências

- Dois testes impedem que os scripts se separem: todo `.ps1` precisa de um `.sh` com o mesmo nome, e todo `.sh` precisa estar marcado como executável no Git.
- Mudou um `.ps1`? Mude o `.sh` junto (e vice-versa).
- No Windows, o `.sh` roda no Git Bash só para teste: lá o `chmod` não protege o `.env`, e o script avisa isso. No Windows, o certo continua sendo o `.ps1`.
- Vigiar: o `launchd` e o `cron` começam com um PATH mínimo; o `rodar-rotina.sh` acrescenta os caminhos do Homebrew e do Docker.

## Explicação para a pessoa usuária

Antes, quem tinha Mac ou Linux precisava digitar uns dez comandos e lembrar de trancar o arquivo de senhas. Agora é um comando só, igual ao Windows: `./scripts/configurar.sh`. Cada sistema tem o seu "despertador" para a rotina diária (Agendador de Tarefas, `launchd`, `cron`), e o script de agendar escolhe o certo sozinho. E o GitHub passou a testar cada mudança também num Mac, então ninguém precisa ter um Mac em casa para saber que funciona.
