# ADR-0021: Aprovação presa ao conteúdo, bilhetes no banco e chave privada separada

- **Status:** Proposto (vira Aceito quando a pessoa usuária aprovar o pull request)
- **Data:** 2026-11-30
- **Atualizado por:** [ADR-0022](0022-chave-privada-em-env-portao.md) (o arquivo `portao.env` passou a se chamar `.env.portao`)
- **Decidido por:** a pessoa usuária (pediu as correções e escolheu 24 h), com sugestão da IA
- **Origem:** comparação com a proposta de arquitetura multiagente MCP (Security Kernel), que
  apontou três lacunas na aprovação antes de o Candidator ser ligado na Etapa 7.

## Contexto

O bilhete de autorização (ADR-0009) já impedia fabricar uma aprovação, mas tinha quatro
pontos fracos:

1. **Validade divergente:** o REGRAS.md diz 24 h; o código aceitava até 72 h.
2. **Não prendia o conteúdo:** dizia "candidatar na vaga X", mas não qual CV nem quais
   respostas. O que sai podia ser diferente do que a pessoa usuária viu na prévia.
3. **Uso único só dentro de um processo:** o registro de bilhetes usados ficava na memória.
   A rotina e um comando manual podiam usar o mesmo bilhete.
4. **Chave privada no `.env` de todos:** a ADR-0009 diz que só o portão de aprovação tem a
   chave que assina, mas ela estava no mesmo `.env` que a rotina, a análise e o CV leem.

## Opções consideradas

| Ponto         | Opção escolhida                                                           | Alternativa                                                            |
| ------------- | ------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| Validade      | **24 h no código, como no REGRAS.md** (escolha da pessoa usuária)         | Mudar o REGRAS.md para 72 h                                            |
| Conteúdo      | **Impressão digital SHA-256 do pacote dentro do bilhete assinado**        | Guardar o pacote inteiro no bilhete (bilhete enorme, com dado pessoal) |
| Uso único     | **Tabela `bilhetes_usados` com o nonce como chave primária**              | Arquivo local com trava (não funciona bem entre processos no Windows)  |
| Auditoria     | **Na mesma tabela: datas e resultado abertos, ação/vaga/pacote cifrados** | Log em texto (histórico de candidaturas é dado pessoal, regra 2)       |
| Chave privada | **Arquivo próprio `portao.env`, lido só por `ConfiguracaoPortao`**        | Container separado já agora (é o passo seguinte, ADR-0009)             |

## Decisão

1. `VALIDADE_MAXIMA = 24 h` em `seguranca/autorizacao.py`; `VALIDADE_AUTORIZACAO_HORAS` aceita
   no máximo 24. O validador também confere `exp - iat` (data de emissão dentro do bilhete).
2. `impressao_do_pacote({"cv.pdf": ..., "respostas.json": ..., "indicacao": ...})` calcula o
   SHA-256 de todas as partes, com nome e tamanho de cada uma. `emitir` e
   `validar_e_consumir` recebem essa impressão; o Candidator recalcula a partir dos arquivos de
   verdade e compara com `hmac.compare_digest`. Diferença de um byte: recusa, e o bilhete não é
   gasto. O propósito da assinatura virou `v2`, então bilhetes antigos não valem.
3. `banco/bilhetes.py` (`RegistroNoBanco`) grava cada bilhete usado em `bilhetes_usados`
   (migração 0005). O INSERT falha se o nonce já existir, mesmo com dois processos ao mesmo
   tempo. `registrar_resultado` grava "enviado" ou "falhou" uma única vez; `auditoria()` lista
   o histórico decifrado.
4. A chave privada sai de `Configuracao` e do `.env`. Fica em `portao.env` (fora do Git, da
   imagem Docker e bloqueado para o agente de IA pela guarda, que já barra `*.env`). O
   `configurar.ps1` move a chave de um `.env` antigo e protege o arquivo com `icacls`; o
   `verificar` avisa se ela ainda estiver no `.env`.

## Consequências

- A pessoa usuária roda `.\scripts\configurar.ps1` uma vez: a chave privada vai do `.env` para
  `portao.env`. Nada mais muda no dia a dia.
- O Candidator da Etapa 7 precisa montar o pacote antes da prévia e usar `RegistroNoBanco`.
- **Limite honesto:** `portao.env` ainda é lido pelo mesmo usuário do Windows. Isso tira a
  chave da memória dos agentes (um agente enganado ou com defeito não a tem), mas não protege
  contra um programa malicioso rodando como a pessoa usuária. O isolamento completo continua sendo um
  container ou usuário próprio por agente, obrigatório na Etapa 7 (ADR-0009).
- Testes: `tests/test_autorizacao.py`, `tests/test_bilhetes.py` (SQLite local e PostgreSQL no
  CI), `tests/test_config.py`.

## Explicação para a pessoa usuária

Antes, a sua aprovação dizia "pode candidatar nesta vaga", como um cheque com o nome certo
mas sem o valor. Agora ela diz "pode enviar exatamente este CV e estas respostas": se uma
vírgula mudar, o envio para e pede a sua aprovação de novo. Cada aprovação fica anotada no
banco, então ela só serve uma vez e dá para conferir depois o que foi aprovado e quando. E a
caneta que assina as aprovações saiu da gaveta que todos os agentes abrem: agora fica num
arquivo que só o portão de aprovação lê.
