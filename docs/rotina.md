# Rotina diária e alertas no Telegram (Etapa 6)

Todo dia, no horário que você escolher (padrão 15h), o projeto busca as vagas, dá a nota e
manda no seu Telegram um alerta para cada vaga muito boa e um resumo do dia. Decisão em
[ADR-0020](adr/0020-rotina-diaria-e-telegram.md).

```mermaid
flowchart LR
    AG["Agendador do sistema (15h)<br/>Windows, launchd ou cron"] --> R["rotina"]
    R --> C["coletar<br/>(1 vez por dia)"] --> A["analisar"]
    A --> AL{"Nota 80+ e<br/>ainda não avisada?"}
    AL -->|sim| TG["Telegram: alerta"]
    A --> RES["Telegram: resumo do dia"]
```

## Passo 1: criar o bot do Telegram (uma vez)

1. No Telegram, abra uma conversa com **@BotFather** e mande `/newbot`.
2. Escolha um nome e um usuário para o bot. O BotFather responde com um **token**.
3. Coloque o token no `.env`: `TELEGRAM_BOT_TOKEN=...` (nunca no chat nem no código).
4. Abra a conversa com o seu bot e mande `/start`.
5. Rode `python -m agente_vagas notificar chat`. Ele mostra o número do seu chat; copie
   para `TELEGRAM_CHAT_ID=` no `.env`.
6. Teste: `python -m agente_vagas notificar teste`.

## Passo 2: agendar

**Windows** (Agendador de Tarefas):

```powershell
.\scripts\agendar-rotina.ps1              # todo dia às 15h
.\scripts\agendar-rotina.ps1 -Hora 8:30   # outro horário
.\scripts\agendar-rotina.ps1 -Remover     # desliga
Start-ScheduledTask -TaskName agente-vagas-rotina   # roda agora, para testar
```

**macOS** (`launchd`) e **Linux** (`cron`), com o mesmo script (ADR-0024):

```bash
./scripts/agendar-rotina.sh               # todo dia às 15h
./scripts/agendar-rotina.sh --hora 8:30   # outro horário
./scripts/agendar-rotina.sh --remover     # desliga
./scripts/rodar-rotina.sh                 # roda agora, para testar
```

O computador precisa estar ligado e o Docker aberto. Se ele estiver desligado no horário:
no Windows, a rotina roda quando ele ligar; no macOS, roda quando o Mac acordar (se estava
dormindo) ou no dia seguinte (se estava desligado); no Linux, no dia seguinte. O registro de
cada rodada fica em `dados/logs/`.

## O que chega no Telegram

| Mensagem      | Quando                                     | Conteúdo                                                |
| ------------- | ------------------------------------------ | ------------------------------------------------------- |
| Alerta        | Nota 80+ (`NOTA_ALERTA`), uma vez por vaga | Nota, título, empresa, link e o comando para gerar o CV |
| Resumo do dia | Toda rodada                                | Novas, analisadas, suspeitas, lista, 5 melhores e custo |
| Aviso         | Banco fora do ar ou falha                  | O que fazer                                             |

Nunca vão para o Telegram: seus contatos, o seu perfil ou a análise da IA.

## Rodar à mão

```powershell
python -m agente_vagas rotina            # a rotina inteira
python -m agente_vagas coletar --forcar  # coletar de novo no mesmo dia (uma vez por dia é o padrão)
```
