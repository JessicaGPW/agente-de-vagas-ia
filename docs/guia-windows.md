# Guia: rodar o projeto no Windows com VS Code

Tempo estimado: 30 minutos na primeira vez. Cada passo diz **o que** fazer e **por quê**.

```mermaid
flowchart LR
    A[Instalar programas] --> B[Clonar o repositório]
    B --> C[Abrir no VS Code]
    C --> D[configurar.ps1]
    D --> E[checar.ps1]
    E --> F[Subir o banco no Docker]
```

## 1. Instalar os programas (uma vez só)

Abra o **PowerShell** (menu Iniciar → digite "PowerShell") e rode:

```powershell
winget install --id Git.Git -e
winget install --id Python.Python.3.12 -e
winget install --id Microsoft.VisualStudioCode -e
winget install --id Docker.DockerDesktop -e
winget install --id OpenJS.NodeJS.LTS -e
```

**Por quê:** `winget` é o instalador oficial do Windows; ele baixa as versões certas sem você caçar sites.
O Node.js é usado só pelo Prettier, o formatador de Markdown/JSON/YAML (ver [estilo.md](estilo.md)). O Docker Desktop pede para ativar o **WSL 2** (um Linux leve dentro do Windows): aceite e reinicie o computador.

## 2. Clonar o repositório

```powershell
cd $HOME\Documents
git clone https://github.com/JessicaGPW/agente-de-vagas-ia.git
cd agente-de-vagas-ia
code .
```

Quando o VS Code abrir, aceite **"Instalar extensões recomendadas"** (Python, Ruff, Docker, Mermaid...).
**Por quê:** elas formatam o código ao salvar, mostram erros na hora e desenham os diagramas dos `.md`.

## 3. Permitir scripts do projeto (uma vez só)

O Windows bloqueia scripts `.ps1` por padrão. Libere só para o seu usuário:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

**Por quê:** `RemoteSigned` permite scripts criados no seu computador e continua bloqueando scripts baixados sem assinatura.

## 4. Configurar o ambiente

No terminal do VS Code (`` Ctrl+` ``):

```powershell
.\scripts\configurar.ps1
```

O script:

1. cria um ambiente isolado de Python (`.venv`), para as bibliotecas do projeto não se misturarem com as do sistema;
2. instala as dependências;
3. ativa o **pre-commit**, que barra o commit se encontrar senha, chave ou erro;
4. cria o `.env` com chaves aleatórias e **restringe o acesso a ele só ao seu usuário do Windows**;
5. roda `python -m agente_vagas verificar`.

Depois, no canto inferior direito do VS Code, confirme que o interpretador é `.venv`.

## 5. Conferir que está tudo certo

```powershell
.\scripts\checar.ps1
```

Roda as mesmas verificações que o GitHub roda em cada pull request: estilo, tipos, segurança e testes.
Também dá para usar **Terminal → Executar Tarefa…** no VS Code e escolher a tarefa.

## 6. Subir o banco de dados

Abra o Docker Desktop e espere ficar verde. Depois:

```powershell
docker compose up -d banco
```

**Por quê:** o PostgreSQL roda numa "caixa" isolada e só aceita conexões do seu próprio computador (`127.0.0.1`).

Depois, crie as tabelas e faça a primeira coleta:

```powershell
python -m agente_vagas banco atualizar
python -m agente_vagas coletar
python -m agente_vagas vagas
```

Detalhes em [banco.md](banco.md).

## Rotina de trabalho

```powershell
git checkout -b minha-mudanca     # nunca trabalhe direto na main
# ... edita ...
.\scripts\checar.ps1
git add .
git commit -m "descreve a mudança"  # o pre-commit roda aqui
git push -u origin minha-mudanca    # depois abra o pull request no GitHub
```

## Usar o Claude Code neste projeto

Abra o Claude Code **pelo terminal do VS Code** com o `.venv` ativo (o VS Code ativa sozinho ao abrir a pasta).
Assim ele encontra o `python` e a guarda do projeto (`.claude/hooks/guarda.py`, ADR-0012) funciona: ela impede o agente de ler o `.env` e o export do LinkedIn e barra comandos perigosos.
Se aparecer "Bloqueado pela guarda do projeto", é a proteção agindo: leia o motivo e não tente contornar.

## Problemas comuns

| Sintoma                                | Causa provável                          | Solução                                                                   |
| -------------------------------------- | --------------------------------------- | ------------------------------------------------------------------------- |
| `py` não é reconhecido                 | Python fora do PATH                     | Reinstale marcando "Add to PATH" ou reinicie o terminal                   |
| "execução de scripts foi desabilitada" | Política do PowerShell                  | Passo 3                                                                   |
| `docker` não responde                  | Docker Desktop fechado ou WSL desligado | Abra o Docker Desktop e espere ficar verde                                |
| pre-commit barrou o commit             | Encontrou um problema                   | Leia a mensagem; se foi o gitleaks, **remova o segredo** e troque a chave |
| Claude Code: erro ao rodar `guarda.py` | `python` fora do PATH do Claude Code    | Abra o Claude Code pelo terminal do VS Code com o `.venv` ativo           |
