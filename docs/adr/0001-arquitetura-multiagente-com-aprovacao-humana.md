# ADR-0001: Arquitetura multiagente com aprovação humana

- **Status:** Proposto (aguardando a pessoa usuária)
- **Data:** 2026-11-27
- **Decidido por:** a pessoa usuária (com sugestão da IA)

## Contexto

O sistema vai lidar com dados pessoais e pode agir em sites externos (candidaturas). Precisamos limitar o estrago de qualquer erro da IA ou de texto malicioso dentro de vagas.

## Opções consideradas

| Opção                                                                     | Prós                                         | Contras                                     |
| ------------------------------------------------------------------------- | -------------------------------------------- | ------------------------------------------- |
| Um agente único que faz tudo                                              | Simples de começar                           | Se errar ou for enganado, tem acesso a tudo |
| Vários agentes com uma função cada, orquestrados, com portão de aprovação | Erros ficam contidos; cada passo é auditável | Um pouco mais de código                     |
| Framework pronto de agentes desde o início                                | Muitas funções prontas                       | Mais difícil de entender e de auditar       |

## Decisão

Vários agentes especializados (Coletor, Analista ATS, Redator de CV, Notificador, Candidator), coordenados por um Orquestrador simples em Python, com mínimo privilégio e um portão de aprovação humana para toda ação externa. LinkedIn só via export oficial.

## Consequências

- Ganhamos segurança e rastreabilidade.
- Escrevemos um pouco mais de código no começo.
- Vigiar: custo de tokens por rodada e mudanças no site da Radix.

## Explicação para a pessoa usuária

Em vez de um "faz-tudo" com a chave da casa inteira, temos uma pequena equipe em que cada um só tem a chave do seu cômodo. E a porta da rua (candidatar, enviar algo) só abre com a sua assinatura.
