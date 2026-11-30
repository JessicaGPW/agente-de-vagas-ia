# ADR-0021: Bilhete de aprovação de 24 h, preso ao CV e às respostas, com registro no banco

- **Status:** Aceito
- **Data:** 2026-11-30
- **Decidido por:** a pessoa usuária (pedido: "vale o que está no REGRAS.md"), com sugestão da IA

## Contexto

Uma revisão comparou o portão de aprovação (`seguranca/autorizacao.py`) com a regra 3 do
`REGRAS.md` e encontrou quatro diferenças:

1. O código aceitava bilhetes de até **72 h**; a regra diz **24 h**.
2. O bilhete prendia só a ação e a vaga. Dava para aprovar um CV e enviar **outro CV** ou
   **outras respostas** com o mesmo bilhete.
3. O registro de bilhetes usados existia só em memória: ao reiniciar o programa, um bilhete
   já usado voltava a valer (dentro da validade).
4. A chave privada que assina os bilhetes ficava no `.env`, que a configuração geral (e
   portanto qualquer agente) carrega.

## Decisão

| Ponto                  | Antes                                 | Agora                                                                                                     |
| ---------------------- | ------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| Validade máxima        | 72 h                                  | **24 h**, conferida ao emitir, ao validar e na configuração (`VALIDADE_AUTORIZACAO_HORAS` ≤ 24)           |
| O que o bilhete prende | ação + vaga                           | ação + vaga + **SHA-256 do pacote** (arquivo do CV + respostas do formulário), `hash_do_pacote`           |
| Uso único              | `RegistroEmMemoria`                   | `RegistroDeBilhetesNoBanco`: tabela `bilhetes_usados` com o nonce como chave primária (migração 0005)     |
| Chave privada          | `CHAVE_AUTORIZACAO_PRIVADA` no `.env` | arquivo próprio `dados/chave-aprovacao.key`, lido só pelo portão (`ler_chave_privada`) na hora de assinar |

- O formato do bilhete mudou (propósito `v2`): bilhetes antigos deixam de valer.
- `configurar.ps1` move sozinho a chave privada de um `.env` antigo para `dados\`, sem trocar o par.
- `verificar` avisa se a chave privada ainda estiver no `.env`.
- A pasta `dados/` já é protegida pela guarda do agente (ADR-0012) e pelas permissões do
  Windows (só o seu usuário).

## Consequências

- O Candidator (Etapa 7) precisa calcular o `hash_do_pacote` do que vai enviar **no momento
  do envio**; se for diferente do aprovado, nada sai.
- Mudar uma vírgula no CV depois de aprovar exige aprovar de novo. É de propósito.
- O isolamento completo (cada agente em processo/container próprio, ADR-0009) continua
  previsto para a Etapa 7. Esta decisão já tira a chave do caminho dos outros agentes.

Testes: `tests/test_autorizacao.py` (24 h, CV ou resposta trocados, chave fora da
configuração) e `tests/test_banco.py` (registro persistente e concorrência no PostgreSQL).

## Explicação para a pessoa usuária

Pense no bilhete como uma assinatura sua num envelope lacrado. Antes, a assinatura dizia só
"pode mandar para a vaga X", e alguém poderia trocar o conteúdo do envelope. Agora ela diz
"pode mandar **este** CV e **estas** respostas para a vaga X, até amanhã a esta hora", e o
lacre quebra se qualquer coisa mudar. Além disso, a lista de envelopes já enviados fica
anotada no banco (não se perde se o computador desligar), e a caneta que assina fica
guardada numa gaveta só sua, longe dos outros agentes.
