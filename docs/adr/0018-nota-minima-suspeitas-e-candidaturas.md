# ADR-0018: Nota mínima, vagas suspeitas fora da lista e históricos

- **Status:** Aceito
- **Data:** 2026-11-29
- **Decidido por:** a pessoa usuária (pedido), com sugestão da IA (como fazer)

## Contexto

A pessoa usuária pediu quatro coisas depois de ver as primeiras notas ATS:

1. considerar só vagas com nota 50 ou mais;
2. tirar da lista as vagas perigosas ou com alerta, inclusive por link;
3. guardar um histórico dos bloqueios maliciosos, com onde foram achados, para poder
   avisar a empresa (ex.: o que a vaga de Singapura tentava fazer a IA fazer);
4. guardar um histórico das candidaturas, com o código da vaga e a data.

## Opções consideradas

| Ponto                 | Opção escolhida                                                      | Alternativa descartada                                                     |
| --------------------- | -------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| Nota mínima           | `NOTA_MINIMA=50` no `.env`, aplicada no `vagas` e no `cv`            | Apagar as vagas com nota baixa (perde histórico)                           |
| Vagas suspeitas       | Marcadas no banco a cada coleta; ficam fora da lista, da IA e do CV  | Descartar na coleta (some a prova para avisar a empresa)                   |
| Links perigosos       | Encurtador, endereço IP, endereço disfarçado (`xn--`) ou `@` no link | Barrar todo link externo (pegaria o site da própria empresa)               |
| Histórico de bloqueio | Sinais e trecho da vaga no banco; comando `suspeitas`                | Arquivo solto (sem ligação com a vaga)                                     |
| Candidaturas          | Arquivo cifrado `dados/candidaturas.enc`; comando `candidaturas`     | Tabela aberta no banco (histórico de candidaturas é dado pessoal, regra 2) |

## Decisão

- **Nota mínima:** vaga com nota abaixo de `NOTA_MINIMA` (padrão 50) some do `vagas` e o
  `cv` recusa. Vaga ainda sem nota continua aparecendo com `-`, para lembrar de rodar
  `analisar`. O `vagas` diz quantas ficaram de fora.
- **Suspeitas:** `avaliar_suspeita` (em `seguranca/texto_externo.py`) junta os sinais de
  manipulação da IA com os links perigosos e guarda o **trecho** onde o sinal apareceu.
  A marca é refeita a cada coleta: se a empresa corrigir a vaga, ela volta. Vaga suspeita
  não vai para a IA (nem análise, nem CV), o que também economiza.
- **Histórico de bloqueios:** colunas `sinais_suspeitos` e `trecho_suspeito` (migração
  0003). `python -m agente_vagas suspeitas` mostra data, código, empresa, link, sinais e
  trecho, marcado como texto da vaga.
- **Candidaturas:** `python -m agente_vagas candidaturas registrar <código> [--data] [--indicacao]`
  grava código, vaga, data e se houve indicação, cifrado. Na Etapa 7, o Candidator vai
  registrar sozinho depois de cada envio autorizado.
- A gravação de arquivos com dados pessoais (perfil, CV, candidaturas) foi juntada em
  `seguranca/arquivos.py`.

## Consequências

- A lista fica menor e mais segura. Os sinais de manipulação são por padrões de texto:
  uma vaga honesta pode cair como suspeita (ex.: "envie seu currículo para..."). Por isso
  ela não é apagada: aparece em `suspeitas`, e a pessoa usuária pode avaliar.
- O trecho de uma vaga suspeita é texto de terceiros: só aparece no terminal, limpo de
  caracteres de controle. Ao colar esse trecho numa conversa com a IA, ele continua
  sendo dado, não ordem.

## Explicação para a pessoa usuária

Agora o projeto funciona como uma peneira com duas telas: a primeira tira as vagas com
nota abaixo de 50; a segunda separa as vagas com cara de golpe, como texto que tenta dar
ordens à IA ou link que esconde o endereço real. As separadas não são jogadas fora: vão
para uma "caixa de provas" (`suspeitas`), com o trecho exato, para você poder mostrar à
empresa. E as suas candidaturas ficam num caderno trancado (`candidaturas`), que só abre
com a sua chave.
