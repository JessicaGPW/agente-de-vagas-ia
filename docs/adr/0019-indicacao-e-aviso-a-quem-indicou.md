# ADR-0019: Indicação no formulário e aviso por e-mail a quem indicou (Etapa 7)

- **Status:** Proposto (será implementado na Etapa 7, junto com a candidatura automática)
- **Data:** 2026-11-29
- **Decidido por:** a pessoa usuária (pedido), com sugestão da IA (como fazer com segurança)

## Contexto

Muitos formulários de candidatura perguntam "foi indicado por alguém da empresa?". Quem
tem um contato na empresa pode querer:

1. responder "sim" e preencher o e-mail de quem indicou nas candidaturas daquela empresa;
2. depois do envio, mandar um e-mail automático a essa pessoa dizendo que usou a
   indicação na vaga "tal", com o código da vaga.

As duas coisas são ações externas (regra 3) e envolvem dado pessoal de outra pessoa (o
e-mail de quem indicou). A candidatura automática ainda não existe: é a Etapa 7.

## Opções consideradas

| Ponto                    | Opção sugerida                                                      | Alternativa                                                         |
| ------------------------ | ------------------------------------------------------------------- | ------------------------------------------------------------------- |
| Onde fica o e-mail       | Só no `.env` (ex.: `INDICACAO_<EMPRESA>_EMAIL`)                     | No código, na memória ou no chat (proibido pela regra 2)            |
| Quando marcar indicação  | Só em vagas da empresa onde a pessoa que indicou trabalha           | Em toda candidatura (seria falso nas outras empresas)               |
| Aprovação da candidatura | O bilhete da Etapa 7 diz "com indicação" e aparece na prévia        | Marcar sem mostrar                                                  |
| Aprovação do e-mail      | Segundo bilhete, só para o aviso, depois de a candidatura dar certo | Enviar junto, sem aprovação (viola a regra 3: uma ação por bilhete) |
| Como enviar o e-mail     | A decidir na Etapa 7 (ex.: API de e-mail por HTTPS)                 | SMTP direto (exige abrir outra porta além da 443)                   |

## Decisão proposta

- O e-mail de quem indicou fica só no `.env`. Nunca vai para log, memória, commit, IA ou chat.
- Na Etapa 7, a prévia de cada candidatura mostra "Indicação: sim" e só segue com o
  bilhete assinado pela pessoa usuária.
- Depois do envio confirmado, o projeto monta o aviso (texto fixo: nome da vaga, código e
  link; sem CV) e pede um segundo bilhete. Sem aprovação, nada é enviado.
- O histórico de candidaturas (ADR-0018) já guarda `indicacao`.
- O domínio do serviço de e-mail entra na lista `notificador` só quando for escolhido, com
  ADR própria.

## Consequências

- Nada disso funciona antes da Etapa 7; até lá, registre à mão com
  `candidaturas registrar <código> --indicacao`.
- Antes de ativar, confirme com quem indicou que a pessoa concorda em ser indicada e em
  receber os avisos.

## Explicação para a pessoa usuária

É como pedir para alguém colocar o seu nome numa carta: o projeto só escreve o e-mail de
quem te indicou no formulário quando você aprovar aquela candidatura, e só manda o aviso
quando você aprovar o aviso. O e-mail fica guardado no mesmo lugar das suas senhas (o
`.env`), nunca no código nem nas conversas.
