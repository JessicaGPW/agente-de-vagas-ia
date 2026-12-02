# Guia de instalação: Windows, macOS e Linux

Tempo estimado: 30 a 40 minutos na primeira vez. Cada passo diz **o que** fazer e **por quê**, primeiro no Windows, depois no macOS e no Linux quando o comando muda. As decisões estão no [ADR-0002](adr/0002-python-windows-vscode.md) e no [ADR-0024](adr/0024-macos-e-linux.md).

```mermaid
flowchart LR
    A[Instalar programas] --> B[Clonar o repositório]
    B --> C[Abrir no editor]
    C --> D["configurar<br/>(.ps1 ou .sh)"]
    D --> E["checar<br/>(.ps1 ou .sh)"]
    E --> F[Subir o banco no Docker]
    F --> G["agendar-rotina<br/>(opcional)"]
```

## O seu caminho, em uma tabela

|                       | Windows 10 ou 11                       | macOS                          | Linux (ex.: Ubuntu)            |
| --------------------- | -------------------------------------- | ------------------------------ | ------------------------------ |
| Terminal              | PowerShell                             | Terminal (ou iTerm2)           | Terminal                       |
| Instalador de pacotes | `winget` (já vem no Windows)           | Homebrew                       | `apt` (ou `dnf` no Fedora)     |
| Scripts do projeto    | `.\scripts\*.ps1`                      | `./scripts/*.sh`               | `./scripts/*.sh`               |
| Python do projeto     | `.\.venv\Scripts\python.exe`           | `.venv/bin/python`             | `.venv/bin/python`             |
| Docker                | Docker Desktop                         | Docker Desktop ou OrbStack     | Docker Engine (ou Desktop)     |
| Agendador da rotina   | Agendador de Tarefas                   | `launchd`                      | `cron`                         |
| Proteção do `.env`    | `icacls` (só o seu usuário do Windows) | `chmod 600` (só o seu usuário) | `chmod 600` (só o seu usuário) |

## 1. Instalar os programas (uma vez só)

Você precisa de **Git**, **Python 3.12**, **Docker** e **Node.js** (o Node.js é usado só pelo Prettier, o formatador de Markdown/JSON/YAML; ver [estilo.md](estilo.md)). O editor é opcional: veja as alternativas logo abaixo.

**Windows.** Abra o **PowerShell** (menu Iniciar → digite "PowerShell") e rode:

```powershell
winget install --id Git.Git -e
winget install --id Python.Python.3.12 -e
winget install --id Microsoft.VisualStudioCode -e
winget install --id Docker.DockerDesktop -e
winget install --id OpenJS.NodeJS.LTS -e
```

`winget` é o instalador oficial do Windows: ele baixa as versões certas sem você caçar sites. O Docker Desktop pede para ativar o **WSL 2** (um Linux leve dentro do Windows): aceite e reinicie o computador.

**macOS.** Abra o **Terminal** (Spotlight: `Cmd + Espaço` → "Terminal"). Primeiro instale o [Homebrew](https://brew.sh), o instalador de programas mais usado no Mac, com o comando que aparece no site dele. Depois:

```bash
brew install git python@3.12 node
brew install --cask visual-studio-code docker
```

O `--cask` instala programas com janela (VS Code e Docker Desktop). Abra o Docker Desktop uma vez pelo Launchpad para ele terminar a instalação.

**Linux (Ubuntu 24.04 ou Debian).** No Terminal:

```bash
sudo apt update
sudo apt install git python3.12 python3.12-venv nodejs npm
```

Para o Docker, siga o guia oficial do [Docker Engine para Ubuntu](https://docs.docker.com/engine/install/ubuntu/). Depois, para usar o `docker` sem `sudo`, rode `sudo usermod -aG docker $USER` e saia e entre de novo na sua sessão. No Fedora, troque `apt` por `dnf`.

### Alternativas de editor

Qualquer editor de texto serve: o projeto não depende de nenhum. O VS Code é o recomendado porque o repositório já traz as configurações dele.

| Editor                                                               | Sistemas | Por que escolher                                                                                                        |
| -------------------------------------------------------------------- | -------- | ----------------------------------------------------------------------------------------------------------------------- |
| [VS Code](https://code.visualstudio.com) (recomendado)               | os três  | Grátis. Lê a pasta `.vscode/`: extensões recomendadas, formatação ao salvar e tarefas prontas                           |
| [Cursor](https://cursor.com)                                         | os três  | É um VS Code com IA embutida; aproveita a mesma pasta `.vscode/`                                                        |
| [PyCharm](https://www.jetbrains.com/pycharm/)                        | os três  | Feito para Python. Aponte o interpretador para `.venv` (Settings → Python Interpreter → Add → Existing)                 |
| Só o Terminal + um editor simples (Bloco de Notas, TextEdit, `nano`) | os três  | Nada a instalar. Todos os comandos do projeto rodam no terminal. No TextEdit, use Formatar → Converter em Texto Simples |

### Alternativas de Docker

O Docker só roda o banco de dados (PostgreSQL). Escolha um:

| Opção                                                             | Sistemas | Observação                                                                                                   |
| ----------------------------------------------------------------- | -------- | ------------------------------------------------------------------------------------------------------------ |
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) | os três  | Tem janela. Grátis para uso pessoal, estudo e empresas pequenas; empresas grandes pagam licença              |
| [OrbStack](https://orbstack.dev)                                  | só macOS | Mais leve e rápido no Mac. Grátis para uso pessoal; uso comercial é pago. Os comandos `docker` são os mesmos |
| [Docker Engine](https://docs.docker.com/engine/install/)          | só Linux | Grátis e sem janela; liga junto com o computador. É o que os servidores usam                                 |

## 2. Clonar o repositório

**Windows:**

```powershell
mkdir C:\projetos -Force
cd C:\projetos
git clone https://github.com/JessicaGPW/agente-de-vagas-ia.git
cd agente-de-vagas-ia
code .
```

**macOS e Linux:**

```bash
mkdir -p ~/projetos && cd ~/projetos
git clone https://github.com/JessicaGPW/agente-de-vagas-ia.git
cd agente-de-vagas-ia
code .
```

**Por que fora de Documentos:** se a pasta Documentos estiver sincronizada com o OneDrive (Windows) ou com o iCloud Drive (macOS), o seu `.env` e o export do LinkedIn iriam para a nuvem. O `verificar` avisa se perceber isso. No macOS, o sistema também impede o agendador de ler Documentos e Mesa sem permissão extra.

`code .` abre a pasta no VS Code (no macOS, se não funcionar, abra o VS Code, aperte `Cmd + Shift + P` e rode "Shell Command: Install 'code' command in PATH"). Quando o VS Code abrir, aceite **"Instalar extensões recomendadas"** (Python, Ruff, Docker, Mermaid...). **Por quê:** elas formatam o código ao salvar, mostram erros na hora e desenham os diagramas dos `.md`.

## 3. Permitir scripts do projeto (só no Windows, uma vez só)

O Windows bloqueia scripts `.ps1` por padrão. Libere só para o seu usuário:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

**Por quê:** `RemoteSigned` permite scripts criados no seu computador e continua bloqueando scripts baixados sem assinatura. No macOS e no Linux, os scripts `.sh` já vêm marcados como executáveis pelo Git.

## 4. Configurar o ambiente

No terminal do editor (no VS Code: `` Ctrl+` ``) ou no terminal do sistema, dentro da pasta do projeto:

| Windows                    | macOS e Linux             |
| -------------------------- | ------------------------- |
| `.\scripts\configurar.ps1` | `./scripts/configurar.sh` |

O script:

1. cria um ambiente isolado de Python (`.venv`), para as bibliotecas do projeto não se misturarem com as do sistema;
2. instala as dependências, conferindo o hash de cada uma (ADR-0009);
3. ativa o **pre-commit**, que barra o commit se encontrar senha, chave ou erro;
4. cria o `.env` com chaves aleatórias e a chave que assina aprovações no `.env.portao` (ADR-0022), e **restringe o acesso a eles e às pastas de dados só ao seu usuário**;
5. roda `python -m agente_vagas verificar`.

Pode rodar de novo quando quiser: ele só completa o que falta e corrige permissões, sem trocar as suas chaves.

Depois, **ative o `.venv`** para o terminal usar o Python do projeto. O VS Code faz isso sozinho ao abrir a pasta: confira `.venv` no canto inferior direito; se não aparecer (comum no macOS e no Linux), aperte `Ctrl + Shift + P` (`Cmd + Shift + P` no Mac), rode "Python: Select Interpreter" e escolha o `.venv`. No terminal do sistema:

| Windows                        | macOS e Linux               |
| ------------------------------ | --------------------------- |
| `.\.venv\Scripts\Activate.ps1` | `source .venv/bin/activate` |

## 5. Conferir que está tudo certo

| Windows                | macOS e Linux         |
| ---------------------- | --------------------- |
| `.\scripts\checar.ps1` | `./scripts/checar.sh` |

Roda as mesmas verificações que o GitHub roda em cada pull request: estilo, tipos, segurança e testes. No VS Code, também dá para usar **Terminal → Executar Tarefa…** e escolher a tarefa.

## 6. Subir o banco de dados

Abra o Docker Desktop (ou o OrbStack) e espere ficar pronto. No Linux com Docker Engine, ele já está ligado. Depois, com o `.venv` ativo:

```bash
docker compose up -d banco
python -m agente_vagas banco atualizar
python -m agente_vagas coletar
python -m agente_vagas vagas
```

**Por quê:** o PostgreSQL roda numa "caixa" isolada e só aceita conexões do seu próprio computador (`127.0.0.1`). Detalhes em [banco.md](banco.md).

## 7. Agendar a rotina diária (opcional)

A rotina coleta, dá nota e manda o resumo no Telegram ([rotina.md](rotina.md)). Cada sistema tem o seu agendador, e o script certo cuida dele:

| Sistema | Comando                                   | Agendador            | Computador desligado ou dormindo no horário                 |
| ------- | ----------------------------------------- | -------------------- | ----------------------------------------------------------- |
| Windows | `.\scripts\agendar-rotina.ps1 -Hora 8:30` | Agendador de Tarefas | Roda quando o computador ligar                              |
| macOS   | `./scripts/agendar-rotina.sh --hora 8:30` | `launchd`            | Dormindo: roda ao acordar. Desligado: espera o dia seguinte |
| Linux   | `./scripts/agendar-rotina.sh --hora 8:30` | `cron`               | Espera o dia seguinte                                       |

Sem `--hora` (ou `-Hora`), o horário é 15h. Para tirar o agendamento: `-Remover` no Windows, `--remover` no macOS e no Linux. Os registros ficam em `dados/logs/rotina-AAAA-MM.log`.

**No Linux, para rodar mesmo com o computador desligado no horário:** use um timer do `systemd` com `Persistent=true` no lugar do `cron`. É opcional e mais avançado; o script não faz isso por você.

## Rotina de trabalho

```bash
git checkout -b minha-mudanca     # nunca trabalhe direto na main
# ... edita ...
./scripts/checar.sh               # no Windows: .\scripts\checar.ps1
git add .
git commit -m "descreve a mudança"  # o pre-commit roda aqui
git push -u origin minha-mudanca    # depois abra o pull request no GitHub
```

## Usar o Claude Code neste projeto

Abra o Claude Code **pelo terminal do editor** com o `.venv` ativo (o VS Code ativa sozinho ao abrir a pasta). No terminal do sistema, ative o `.venv` antes (passo 4).
Assim ele encontra o `python` e a guarda do projeto (`.claude/hooks/guarda.py`, ADR-0012) funciona: ela impede o agente de ler o `.env` e o export do LinkedIn e barra comandos perigosos.
Se aparecer "Bloqueado pela guarda do projeto", é a proteção agindo: leia o motivo e não tente contornar.

## Problemas comuns

| Sintoma                                                          | Sistema      | Causa provável                       | Solução                                                                                 |
| ---------------------------------------------------------------- | ------------ | ------------------------------------ | --------------------------------------------------------------------------------------- |
| `py` ou `python` não é reconhecido                               | Windows      | Python fora do PATH                  | Reinstale marcando "Add to PATH" ou reinicie o terminal                                 |
| "execução de scripts foi desabilitada"                           | Windows      | Política do PowerShell               | Passo 3                                                                                 |
| `Python 3.12 não encontrado`                                     | macOS, Linux | Python 3.12 não instalado            | macOS: `brew install python@3.12`. Linux: `sudo apt install python3.12 python3.12-venv` |
| `ensurepip is not available`                                     | Linux        | Falta o pacote do `venv`             | `sudo apt install python3.12-venv`, apague a pasta `.venv` e rode o configurar de novo  |
| `permission denied: ./scripts/configurar.sh`                     | macOS, Linux | Script sem permissão de execução     | Rode `bash scripts/configurar.sh` ou `chmod +x scripts/*.sh`                            |
| `docker` não responde                                            | os três      | Docker Desktop/OrbStack fechado      | Abra e espere ficar pronto. No Windows, confira se o WSL está ligado                    |
| `permission denied while trying to connect to the Docker daemon` | Linux        | Seu usuário fora do grupo `docker`   | `sudo usermod -aG docker $USER`, depois saia e entre de novo na sessão                  |
| Rotina agendada não roda; log com "Operation not permitted"      | macOS        | Projeto dentro de Documentos ou Mesa | Mova o projeto para `~/projetos` e agende de novo                                       |
| pre-commit barrou o commit                                       | os três      | Encontrou um problema                | Leia a mensagem; se foi o gitleaks, **remova o segredo** e troque a chave               |
| Claude Code: erro ao rodar `guarda.py`                           | os três      | `python` fora do PATH do Claude Code | Abra o Claude Code pelo terminal do editor com o `.venv` ativo                          |
