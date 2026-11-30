# ADR-0020: Rotina diária no Agendador do Windows, com alertas no Telegram

- **Status:** Aceito
- **Data:** 2026-11-29
- **Decidido por:** a pessoa usuária (com sugestão da IA)

## Contexto

A Etapa 6 transforma os comandos manuais (`coletar`, `analisar`, `vagas`) numa rotina que
roda sozinha todo dia e avisa a pessoa usuária no celular. Precisamos decidir onde ela roda, como
avisar sem vazar dados e como não repetir trabalho (nem coleta, nem alerta).

## Opções consideradas

| Opção                                | Prós                                      | Contras                                                     |
| ------------------------------------ | ----------------------------------------- | ----------------------------------------------------------- |
| A. Agendador de Tarefas do Windows   | Sem custo, dados no PC, sem administrador | Só roda com o PC ligado (roda ao ligar se perdeu o horário) |
| B. Um container por agente, já agora | Mais isolamento                           | Mais trabalho; Docker Desktop precisa estar aberto às 15h   |
| C. Servidor na nuvem                 | Roda com o PC desligado                   | Custo mensal; dados pessoais fora do computador             |

## Decisão

Opção A, escolhida pela pessoa usuária, com a rotina às 15h (horário local). O isolamento por container que a ADR-0009 exige para a Etapa 6/7
protege principalmente a chave privada de autorização, que só passa a ser usada na Etapa 7.
Por isso ele vai junto com a candidatura automática.

- `python -m agente_vagas rotina`: coleta, análise ATS, alertas e resumo. Agendada por
  `scripts\agendar-rotina.ps1` (padrão 15h, com `StartWhenAvailable`). A saída vai para
  `dados\logs\rotina-AAAA-MM.log`.
- **Uma coleta por dia por site** (regra 2) agora é garantida em código, também no `coletar`
  manual (`--forcar` para repetir de propósito).
- **Notificador no Telegram**, só para o `TELEGRAM_CHAT_ID` do `.env`, pela lista
  `notificador` (`api.telegram.org`):
  - alerta para vaga com nota de `NOTA_ALERTA` (80) para cima, **uma vez por vaga**
    (coluna `alertado_em`, migração 0004), no máximo 10 por rodada;
  - resumo do dia: vagas novas, analisadas, suspeitas, quantas estão na lista, as 5
    melhores do dia e o custo da IA.
- **O que vai na mensagem:** título, empresa, nota, link e o código da vaga. Nunca contatos,
  perfil ou a análise da IA (que fala da carreira e fica cifrada). Texto puro, sem
  Markdown/HTML, e sem caracteres de controle.
- **Token do bot:** o Telegram exige o token na URL. Os erros do notificador nunca carregam
  a URL; os logs das bibliotecas HTTP foram desligados; a máscara de logs passou a pegar o
  token colado em `bot...` (achado desta etapa, com teste).

## Consequências

- Se o PC ou o Docker estiverem desligados, a rotina avisa no Telegram que o banco está
  fora do ar (quando o Telegram estiver configurado) e roda de novo no dia seguinte.
- O Telegram (empresa externa) vê títulos de vagas e notas, mas nenhum dado pessoal.
- A Etapa 7 precisa trazer: container próprio para o portão de aprovação e o Candidator,
  registro de bilhetes com UNIQUE e usuário do PostgreSQL sem privilégio de administrador.

## Explicação para a pessoa usuária

É como programar a cafeteira: todo dia às 15h o computador busca as vagas, pede a nota para
a IA e manda um bilhete no seu Telegram com as melhores. Se uma vaga for muito boa, chega
um aviso só dela, uma única vez. O bilhete fala da vaga, nunca de você.
