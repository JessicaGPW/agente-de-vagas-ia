# Agente de vagas com IA: o seu time particular de busca de emprego

![agente de vagas ia](docs/img/social-preview.png)

**Veja funcionando:** o `agente-vagas --help` e o `agente-vagas coletar` buscando as vagas do dia.

https://github.com/user-attachments/assets/e5ba6784-f95f-4291-b424-04218a0a830c

Oi! Eu sou a Jessy, e este é o projeto que eu construí para organizar a minha própria busca de emprego. Ele virou um time de agentes de IA que trabalha para mim todo dia: procura vagas nas empresas que eu escolhi, joga fora o que não tem nada a ver comigo, dá uma nota de 0 a 100 para cada vaga comparando com o meu currículo, me avisa no Telegram quando aparece uma vaga muito boa e monta um CV sob medida para a vaga que eu escolher.

Muita gente me perguntou como fazer igual, então eu tirei tudo o que era meu (CV, histórico, chaves, critérios) e deixei aqui um **modelo pronto para você usar na sua carreira**. Você não precisa saber programar: se conseguir copiar e colar comandos, consegue rodar.

Uma coisa importante desde já: **nada sai do seu computador sem você mandar**. O agente não se candidata sozinho, não manda e-mail sozinho e não inventa experiência no seu CV. Ele prepara, você decide.

## O que ele faz por você

```mermaid
flowchart LR
    A["Busca as vagas<br/>do dia"] --> B["Filtra pelos<br/>seus critérios"]
    B --> C["Nota de 0 a 100<br/>contra o seu perfil"]
    C --> D["Alerta no<br/>seu Telegram"]
    D --> E["Você escolhe<br/>a vaga"]
    E --> F["CV sob medida<br/>em DOCX e PDF"]
```

**ATS** quer dizer _Applicant Tracking System_ (sistema de acompanhamento de candidatos): é o programa que as empresas usam para receber os currículos e filtrar por palavras-chave e requisitos antes de uma pessoa ler. O agente imita essa triagem para te dizer o quanto você combina com cada vaga, e monta um CV que esse sistema consegue ler bem.

| Etapa         | O que acontece                                                                                 | Custa?                 |
| ------------- | ---------------------------------------------------------------------------------------------- | ---------------------- |
| Busca         | Uma vez por dia, lê as páginas de carreira das empresas que você listou                        | Grátis                 |
| Filtro        | Descarta o que você disse que não quer (presencial, estágio, sênior...), sem gastar IA         | Grátis                 |
| Nota ATS      | Uma IA barata compara cada vaga nova com o seu perfil e explica a nota                         | Centavos por vaga      |
| Alertas       | Manda no Telegram as vagas com nota alta e um resumo do dia                                    | Grátis                 |
| CV sob medida | Reescreve o seu CV destacando o que a vaga pede, **sem inventar nada**, e lista o que mudou    | Alguns centavos por CV |
| Histórico     | Guarda as suas candidaturas e as vagas suspeitas (golpe, texto tentando enganar a IA), cifrado | Grátis                 |

## Documentação

Eu documentei cada pedaço, com diagrama e em português simples, para quem quiser entender (ou mudar) alguma coisa:

| Documento                                                 | O que tem lá                                              |
| --------------------------------------------------------- | --------------------------------------------------------- |
| [Guia de instalação](docs/guia-instalacao.md)             | Windows, macOS e Linux, editores, Docker e agendadores    |
| [Seu perfil](docs/perfil.md)                              | como o agente aprende a sua carreira a partir do LinkedIn |
| [Nota ATS](docs/analise-ats.md)                           | como a nota de 0 a 100 é calculada e quanto custa         |
| [Lista de vagas e históricos](docs/vagas-e-historicos.md) | nota mínima, vagas suspeitas e registro de candidaturas   |
| [CV sob medida](docs/cv.md)                               | o que a IA pode e não pode mudar no seu CV                |
| [Rotina diária e Telegram](docs/rotina.md)                | criar o bot, agendar o horário e o que chega no celular   |
| [Panorama semanal](docs/panorama.md)                      | resumo das vagas sem dado pessoal para outro projeto ler  |
| [Banco de dados](docs/banco.md)                           | onde as vagas ficam guardadas                             |
| [Arquitetura](docs/arquitetura.md)                        | quem é cada agente e o que cada um **não** pode fazer     |
| [Segurança](docs/seguranca.md)                            | cada proteção, o código que a garante e o teste que prova |
| [Regras dos agentes](REGRAS.md)                           | as regras que toda IA lê antes de mexer no projeto        |
| [Decisões (ADRs)](docs/adr/)                              | por que cada escolha foi feita, com explicação sem jargão |

## Conteúdo

- [O que tem na pasta](#o-que-tem-na-pasta)
- [Antes de começar: do que você precisa](#antes-de-começar-do-que-você-precisa)
- [Já conhece Python, Git e Docker?](#já-conhece-python-git-e-docker)
- [Nunca usou nada disso?](#nunca-usou-nada-disso)
  - [1. Instale os programas](#1-instale-os-programas)
  - [2. Abra o PowerShell](#2-abra-o-powershell)
  - [3. Baixe o projeto](#3-baixe-o-projeto)
  - [4. Libere os scripts do projeto](#4-libere-os-scripts-do-projeto)
  - [5. Configure tudo de uma vez](#5-configure-tudo-de-uma-vez)
  - [6. Ligue o banco de dados](#6-ligue-o-banco-de-dados)
  - [7. Diga quais empresas e quais vagas você quer](#7-diga-quais-empresas-e-quais-vagas-você-quer)
  - [8. Ensine a sua carreira para o agente](#8-ensine-a-sua-carreira-para-o-agente)
  - [9. Coloque a chave da IA](#9-coloque-a-chave-da-ia)
  - [10. Primeira rodada](#10-primeira-rodada)
- [O dia a dia](#o-dia-a-dia)
- [Ligar os alertas no Telegram](#ligar-os-alertas-no-telegram)
- [macOS e Linux](#macos-e-linux)
- [Problemas comuns](#problemas-comuns)
- [Quer mudar o projeto?](#quer-mudar-o-projeto)
- [Licença](#licença)

## O que tem na pasta

```text
.
├── config/
│   ├── empresas.toml          # AS EMPRESAS que você quer acompanhar (você edita)
│   ├── criterios.toml         # OS SEUS critérios de vaga (você edita)
│   └── dominios_permitidos.toml  # sites que cada agente pode acessar (segurança)
├── src/agente_vagas/          # o código dos agentes
├── scripts/                   # atalhos: .ps1 no Windows, .sh no macOS e Linux
├── docs/                      # a documentação, um assunto por arquivo
├── memoria/                   # a "memória" que as IAs leem para não se perder
├── tests/                     # os testes que provam que as proteções funcionam
├── .env.exemplo               # modelo do arquivo de senhas (o seu .env NUNCA vai para o GitHub)
├── docker-compose.yml         # o banco de dados, numa caixinha isolada
└── REGRAS.md                  # as regras que qualquer IA tem que seguir aqui
```

Três pastas aparecem depois que você usa e **nunca vão para a internet**: `dados/` (seu perfil e histórico, cifrados), `exports/` (o arquivo que você baixa do LinkedIn) e `cvs/` (os CVs gerados).

## Antes de começar: do que você precisa

- Um computador com **Windows 10 ou 11**, **macOS** ou **Linux** (Ubuntu, por exemplo).
- Uns **40 minutos** na primeira vez. Depois, é só deixar rodando.
- O **PDF ou o export do seu perfil do LinkedIn** (eu mostro como baixar).
- Uma **chave de API de IA**, da [Anthropic](https://console.anthropic.com) ou do [OpenRouter](https://openrouter.ai). Você coloca um limite de crédito (eu uso poucos dólares por mês) e só paga o que usar.
- Opcional: uma conta no **Telegram**, para receber os alertas no celular.

## Já conhece Python, Git e Docker?

Então é rapidinho. Você precisa do Python 3.12, Git e Docker. No PowerShell (Windows):

```powershell
git clone https://github.com/JessicaGPW/agente-de-vagas-ia.git
cd agente-de-vagas-ia
.\scripts\configurar.ps1            # cria .venv, instala tudo e gera o .env com chaves aleatórias
docker compose up -d banco          # sobe o PostgreSQL só em 127.0.0.1
# edite config\empresas.toml e config\criterios.toml
# coloque o zip/PDF do LinkedIn em exports\ e a ANTHROPIC_API_KEY (ou OPENROUTER_API_KEY) no .env
python -m agente_vagas perfil importar
python -m agente_vagas coletar
python -m agente_vagas analisar
python -m agente_vagas vagas
python -m agente_vagas cv <código-da-vaga>
.\scripts\agendar-rotina.ps1        # rotina diária às 15h (mude com -Hora 8:30)
```

No macOS e no Linux é igual, trocando os scripts `.ps1` pelos `.sh`:

```bash
git clone https://github.com/JessicaGPW/agente-de-vagas-ia.git
cd agente-de-vagas-ia
./scripts/configurar.sh && source .venv/bin/activate
docker compose up -d banco
# ... os mesmos comandos python -m agente_vagas ...
./scripts/agendar-rotina.sh         # launchd no macOS, cron no Linux (mude com --hora 8:30)
```

O `checar` (`.ps1` ou `.sh`) roda as mesmas verificações do CI (ruff, mypy, bandit, testes).

## Nunca usou nada disso?

Sem problema nenhum. A instalação você faz uma vez só, e eu explico cada palavra estranha que aparecer.

Antes, quatro nomes que vão aparecer bastante:

- **Terminal**: a janela onde você digita comandos em texto, em vez de clicar. No Windows ele se chama **PowerShell**; no macOS e no Linux, **Terminal**.
- **Python**: a linguagem em que o agente foi escrito. Instalar o Python é como instalar o "motor" que faz ele andar.
- **Git**: o programa que baixa o projeto do GitHub e guarda o histórico das mudanças.
- **Docker**: um programa que roda o banco de dados numa "caixinha" isolada, sem bagunçar o seu computador.

Cada passo mostra primeiro o **Windows**. Quando o **macOS** ou o **Linux** forem diferentes, os comandos aparecem logo abaixo. Quer usar outro editor (PyCharm, Cursor ou só o Terminal) ou outro Docker (OrbStack, Docker Engine)? Está tudo no [guia de instalação](docs/guia-instalacao.md).

### 1. Instale os programas

Abra o menu Iniciar, procure por **PowerShell**, abra e cole estes comandos, um de cada vez (aperte Enter depois de cada um):

```powershell
winget install --id Git.Git -e
winget install --id Python.Python.3.12 -e
winget install --id Microsoft.VisualStudioCode -e
winget install --id Docker.DockerDesktop -e
```

O `winget` é o instalador oficial do Windows: ele baixa a versão certa sem você precisar caçar site. O **VS Code** é um editor de texto caprichado, que vai deixar mais fácil abrir e editar os arquivos de configuração.

Na instalação do Docker Desktop ele vai pedir para ativar o **WSL 2** (um Linux pequenininho dentro do Windows). Aceite e **reinicie o computador** quando ele pedir.

Depois de tudo instalado, feche o PowerShell e abra de novo, para ele enxergar os programas novos.

**No macOS:** abra o **Terminal** (`Cmd + Espaço` → "Terminal"), instale o [Homebrew](https://brew.sh) com o comando que aparece no site dele e depois rode:

```bash
brew install git python@3.12
brew install --cask visual-studio-code docker
```

**No Linux (Ubuntu):** `sudo apt install git python3.12 python3.12-venv` e o Docker pelo [guia oficial](https://docs.docker.com/engine/install/ubuntu/).

### 2. Abra o terminal

Se você já fechou, abra de novo: menu Iniciar, digite "PowerShell" e Enter. Para conferir se deu tudo certo:

```powershell
git --version
py -3.12 --version
docker --version
```

No macOS e no Linux, troque `py -3.12 --version` por `python3.12 --version`.

Cada linha tem que mostrar um número de versão. Se aparecer "não é reconhecido como nome de cmdlet" (ou "command not found"), feche e abra o terminal de novo, ou reinicie o computador.

### 3. Baixe o projeto

```powershell
mkdir C:\projetos -Force
cd C:\projetos
git clone https://github.com/JessicaGPW/agente-de-vagas-ia.git
cd agente-de-vagas-ia
code .
```

No macOS e no Linux, troque as duas primeiras linhas por `mkdir -p ~/projetos && cd ~/projetos`.

O `mkdir` cria a pasta, o `cd` (de "change directory") entra nela e o `git clone` baixa o projeto. O `code .` abre a pasta no VS Code. Quando o VS Code abrir, aceite **"Instalar extensões recomendadas"**.

Daqui em diante, use o terminal **de dentro do VS Code**: menu **Terminal → Novo Terminal** (ou `` Ctrl + ` ``).

> **Por que não em Documentos:** se a pasta Documentos estiver sincronizada com o OneDrive (Windows) ou com o iCloud (macOS), o seu currículo e as suas chaves iriam parar na nuvem. O próprio projeto te avisa se perceber isso.

### 4. Libere os scripts do projeto (só no Windows)

O Windows bloqueia scripts por padrão. Este comando libera só os scripts criados no seu computador, só para o seu usuário:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

Se ele perguntar alguma coisa, responda `S` (sim). No macOS e no Linux, pule este passo.

### 5. Configure tudo de uma vez

```powershell
.\scripts\configurar.ps1
```

Esse script faz o trabalho chato por você:

1. cria uma "caixinha" do Python só para o projeto (a pasta `.venv`);
2. instala as bibliotecas que o projeto usa, conferindo que nenhuma foi adulterada;
3. cria o seu arquivo de senhas, o `.env`, já com chaves aleatórias;
4. deixa o `.env` e as pastas de dados pessoais legíveis **só pelo seu usuário**;
5. confere se está tudo certo.

**No macOS e no Linux**, o script é o `.sh`, e depois você ativa a caixinha do Python no terminal:

```bash
./scripts/configurar.sh
source .venv/bin/activate
```

Na primeira vez demora alguns minutos. No canto inferior direito do VS Code, confirme que aparece `.venv` como interpretador do Python.

### 6. Ligue o banco de dados

Abra o **Docker Desktop** (no Windows, pelo menu Iniciar; no macOS, pelo Launchpad) e espere o ícone ficar verde. No Linux com Docker Engine, ele já está ligado. Depois, no terminal:

```powershell
docker compose up -d banco
python -m agente_vagas banco atualizar
```

O primeiro comando liga o banco de dados (onde as vagas ficam guardadas). Ele só aceita conexões do seu próprio computador. O segundo cria as tabelas.

### 7. Diga quais empresas e quais vagas você quer

Este é o passo mais importante, porque é aqui que o agente vira **seu**.

**As empresas.** Abra `config\empresas.toml` no VS Code. Hoje o projeto lê páginas de carreira da plataforma **InHire**, que muitas empresas brasileiras usam. Você reconhece pelo endereço: `https://NOME.inhire.app/vagas`. Para cada empresa, copie o `NOME` do endereço:

```toml
[[inhire]]
tenant = "nomedaempresa"   # o pedaço antes de .inhire.app
empresa = "Nome da Empresa"

[[inhire]]
tenant = "outraempresa"
empresa = "Outra Empresa"
```

**Os critérios.** O `config\criterios.toml` vem **sem filtro**: todas as vagas passam e a IA dá a nota comparando com o seu perfil. Se quiser descartar algo antes (só vaga remota, só alguns níveis, palavras no título), tire o `#` da linha do exemplo e ajuste. Cada linha tem um comentário explicando (ADR-0025).

**O salário.** A pretensão salarial é dado pessoal, então ela fica no `.env`, não no `criterios.toml`. Abra o `.env` e preencha `PRETENSAO_SALARIAL_MINIMA=` (só número, ex.: `5000`). Vagas que informarem salário menor são descartadas; vagas sem salário passam.

### 8. Ensine a sua carreira para o agente

O agente precisa conhecer a sua carreira para dar nota às vagas e escrever o seu CV. Ele aprende pelo LinkedIn, **sem nunca entrar no site** (isso seria contra as regras do LinkedIn):

1. No LinkedIn, abra o seu perfil, clique em **Mais → Salvar em PDF**.
2. (Melhor ainda) Peça o export dos seus dados: **Configurações → Privacidade dos dados → Obter uma cópia dos seus dados**. Chega um `.zip` no seu e-mail.
3. Coloque o PDF e/ou o `.zip` (sem descompactar) na pasta `exports\` do projeto.
4. Rode:

```powershell
python -m agente_vagas perfil importar
python -m agente_vagas perfil ver
```

O perfil é guardado **cifrado** (embaralhado com uma chave que só existe no seu `.env`). O `perfil ver` mostra o que ele entendeu, sem os seus contatos. Confira as empresas e os cargos.

Se você tem GitHub e quer que os seus projetos contem pontos, preencha `GITHUB_USUARIO=` no `.env`.

### 9. Coloque a chave da IA

A nota das vagas e o CV usam uma IA da Anthropic (o Claude). Você tem dois caminhos, escolha um:

- **Anthropic direto**: crie a chave em [console.anthropic.com](https://console.anthropic.com) e cole em `ANTHROPIC_API_KEY=` no `.env`.
- **OpenRouter**: crie a chave em [openrouter.ai](https://openrouter.ai) **com limite de crédito** e cole em `OPENROUTER_API_KEY=`.

Nos dois casos, coloque um limite de gasto no site. O projeto usa o modelo mais barato que resolve para dar nota, e um modelo melhor só na hora de escrever o CV.

**Nunca cole a sua chave no chat de uma IA, num print ou num arquivo que vai para o GitHub.** Ela só existe no `.env`.

### 10. Primeira rodada

```powershell
python -m agente_vagas coletar
python -m agente_vagas analisar
python -m agente_vagas vagas
```

O `coletar` busca as vagas de hoje e mostra quantas passaram no seu filtro (e por que as outras foram descartadas). O `analisar` dá a nota. O `vagas` mostra a lista, da melhor para a pior, cada uma com um código entre colchetes.

Gostou de uma? Gere o CV dela:

```powershell
python -m agente_vagas cv abc123
```

Troque `abc123` pelo código da vaga. O CV aparece na pasta `cvs\`, em Word (DOCX) e PDF, junto com uma lista do que foi mudado e por quê. **Leia antes de mandar.** A IA é proibida de inventar, mas quem assina o CV é você.

## O dia a dia

| Quero...                                     | Comando                                                |
| -------------------------------------------- | ------------------------------------------------------ |
| ver as vagas, da melhor nota para a pior     | `python -m agente_vagas vagas`                         |
| ver a justificativa de cada nota             | `python -m agente_vagas vagas --detalhes`              |
| gerar o CV de uma ou mais vagas              | `python -m agente_vagas cv abc123 d4e5f6`              |
| anotar que me candidatei                     | `python -m agente_vagas candidaturas registrar abc123` |
| ver as minhas candidaturas                   | `python -m agente_vagas candidaturas`                  |
| ver vagas suspeitas que foram bloqueadas     | `python -m agente_vagas suspeitas`                     |
| ver filtros que o agente sugeriu             | `python -m agente_vagas refinamentos`                  |
| aprovar um filtro sugerido                   | `python -m agente_vagas refinamentos aprovar 1`        |
| rodar tudo de uma vez (coleta, nota, alerta) | `python -m agente_vagas rotina`                        |

Uma coisa que eu acho bem legal: o agente pode **sugerir** filtros novos a partir das suas preferências. Por exemplo, se você disse no `criterios.toml` que não quer vagas sênior, ele sugere descartar cargos de liderança que não dizem "sênior" no título. Ele nunca aplica sozinho, só depois que você aprova.

Sempre que abrir o projeto num dia novo, lembre de abrir o Docker Desktop antes (é ele que guarda as vagas).

## Ligar os alertas no Telegram

Esta parte é opcional, mas é a que mais faz diferença no dia a dia: você recebe no celular só as vagas que valem a pena.

1. No Telegram, procure **@BotFather**, mande `/newbot` e siga as perguntas. Ele te dá um **token**.
2. Cole o token em `TELEGRAM_BOT_TOKEN=` no `.env`.
3. Abra a conversa com o seu bot novo e mande `/start`.
4. Rode `python -m agente_vagas notificar chat`, copie o número que aparecer para `TELEGRAM_CHAT_ID=` no `.env`.
5. Teste: `python -m agente_vagas notificar teste`.
6. Agende a rotina diária:

```powershell
.\scripts\agendar-rotina.ps1              # todo dia às 15h
.\scripts\agendar-rotina.ps1 -Hora 8:30   # ou no horário que você quiser
```

No macOS e no Linux: `./scripts/agendar-rotina.sh` (ou `--hora 8:30`).

No Windows, se o computador estiver desligado no horário, a rotina roda quando você ligar. No macOS, roda quando o Mac acordar; no Linux, espera o dia seguinte. Os detalhes estão em [docs/rotina.md](docs/rotina.md).

## macOS e Linux

Os passos acima valem nos três sistemas: o código é o mesmo e o GitHub testa cada mudança em Windows, macOS e Linux (ADR-0024). Só os atalhos mudam:

| Para...                    | Windows                        | macOS e Linux                 |
| -------------------------- | ------------------------------ | ----------------------------- |
| configurar tudo            | `.\scripts\configurar.ps1`     | `./scripts/configurar.sh`     |
| rodar as verificações      | `.\scripts\checar.ps1`         | `./scripts/checar.sh`         |
| agendar a rotina diária    | `.\scripts\agendar-rotina.ps1` | `./scripts/agendar-rotina.sh` |
| rodar a rotina agora       | `.\scripts\rodar-rotina.ps1`   | `./scripts/rodar-rotina.sh`   |
| ativar o Python do projeto | `.\.venv\Scripts\Activate.ps1` | `source .venv/bin/activate`   |

O agendamento usa o agendador de cada sistema: Agendador de Tarefas no Windows, `launchd` no macOS e `cron` no Linux. Detalhes e alternativas no [guia de instalação](docs/guia-instalacao.md).

## Problemas comuns

**"py não é reconhecido" ou "python não é reconhecido".** O terminal ainda não enxerga o Python. Feche e abra o terminal. Se continuar, reinstale o Python marcando a opção "Add Python to PATH".

**"A execução de scripts foi desabilitada neste sistema".** Faltou o [passo 4](#4-libere-os-scripts-do-projeto).

**O `docker` não responde ou dá erro de conexão.** O Docker Desktop está fechado ou ainda ligando. Abra e espere o ícone ficar verde.

**O `vagas` mostra "0 vagas ativas", mas o `coletar` achou vagas.** Isso já aconteceu comigo: o banco estava desligado, então o `coletar` não conseguiu gravar. Abra o Docker Desktop e rode:

```powershell
docker compose up -d banco
python -m agente_vagas banco atualizar
python -m agente_vagas coletar --forcar
```

**"ModuleNotFoundError: No module named ...".** Alguma biblioteca não foi instalada (ou a `.venv` não está ativa). Rode o `.\scripts\configurar.ps1` de novo, ele só completa o que falta.

**O perfil veio com "Experiências (0)".** O LinkedIn às vezes manda um export parcial. Coloque também o PDF do perfil em `exports\` e rode `perfil importar` de novo. O comando `python -m agente_vagas perfil diagnosticar` mostra o que veio no export, sem mostrar nenhum dado seu.

**"Bloqueado pela guarda do projeto" ao usar o Claude Code.** É a proteção funcionando: ela impede que a IA leia o seu `.env`, o seu perfil e os seus CVs. Leia o motivo e não tente contornar.

**O pre-commit barrou o meu commit.** Ele encontrou algo que não deveria ir para o GitHub, geralmente uma senha ou chave. Tire o segredo do arquivo e, por garantia, troque a chave no site.

Tem mais problemas e soluções (inclusive do macOS e do Linux) em [docs/guia-instalacao.md](docs/guia-instalacao.md) e em [memoria/erros-e-solucoes.md](memoria/erros-e-solucoes.md).

## Quer mudar o projeto?

O projeto foi feito para ser mexido com a ajuda de uma IA (eu uso o [Claude Code](https://claude.com/claude-code)). Abra o Claude Code pelo terminal do VS Code, dentro da pasta, e peça o que quiser em português. Ele lê primeiro o [REGRAS.md](REGRAS.md), que obriga qualquer IA a:

- nunca mexer nos seus dados pessoais nem nas suas chaves;
- nunca mandar nada para fora (candidatura, e-mail) sem a sua autorização;
- nunca inventar experiência no seu CV;
- explicar o porquê de cada mudança em linguagem simples;
- registrar cada decisão importante num ADR em [docs/adr/](docs/adr/).

Quer acompanhar outra plataforma de vagas além da InHire? Cada site é um arquivo em `src/agente_vagas/conectores/`, todos seguindo o mesmo contrato (`base.py`). Peça para a IA criar um novo e liberar o domínio em `config/dominios_permitidos.toml`.

Se você usar esse modelo na sua busca de emprego, me conta como foi! Me chama no [LinkedIn](https://www.linkedin.com/in/baptistajessica/). Boa sorte na sua busca. 💜

## Licença

Este modelo usa a licença [MIT](LICENSE) (ADR-0023). Em português simples: **você pode usar, copiar, adaptar e até usar no trabalho, de graça**. A única exigência é manter o aviso de copyright e o texto da licença junto com o código. Não há garantia: use por sua conta.
