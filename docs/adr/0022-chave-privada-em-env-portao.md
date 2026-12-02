# ADR-0022: Chave privada de aprovação em `.env.portao`

- **Status:** Aceito
- **Data:** 2026-12-01
- **Decidido por:** a pessoa usuária (ao aprovar o PR da auditoria), com sugestão da IA
- **Atualiza:** [ADR-0021](0021-aprovacao-presa-ao-conteudo-e-chave-separada.md) (só o nome do arquivo)
- **Origem:** auditoria de segurança de 2026-12-01 do projeto original, achado 1

## Contexto

A ADR-0021 tirou a chave que **assina** aprovações do `.env` e a pôs em `portao.env`,
dizendo que a guarda do agente de IA "já barra `*.env`". A auditoria mostrou que isso só
valia para a ferramenta de leitura. No terminal, a guarda só reconhece nomes que
**começam** com `.env`: `cat portao.env` passava. Um agente de IA enganado por um texto
de vaga poderia ler a chave e fabricar a própria aprovação de candidatura.

A guarda (`.claude/`) não pode ser alterada por um agente (ADR-0012). Então a correção
que um agente consegue fazer sozinho é mudar o nome do arquivo para um que a guarda já bloqueia.

## Opções consideradas

| Opção                                         | Prós                                                                      | Contras                                                                |
| --------------------------------------------- | ------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| A. Renomear para `.env.portao`                | Bloqueado já hoje no terminal e na leitura; não depende de mudar a guarda | Quem já tinha o projeto roda o `configurar.ps1` uma vez (ele renomeia) |
| B. Manter o nome e mudar a regra da guarda    | Nome atual continua                                                       | Só a pessoa usuária pode mudar a guarda; até lá, o buraco fica aberto  |
| C. Container próprio para o portão (ADR-0009) | Proteção de verdade: outro usuário, outro sistema de arquivos             | É trabalho da Etapa 7; não fecha o buraco agora                        |

## Decisão

**A agora, B como reforço (a pessoa usuária aplica) e C na Etapa 7, como já estava previsto.**
O arquivo passa a se chamar `.env.portao`. O `.gitignore` e o `.dockerignore` ganham `.env.*`
(com exceção do `.env.exemplo`). O `configurar.ps1` renomeia o `portao.env` antigo, e o
`verificar` avisa enquanto ele existir. Um teste (`tests/test_guarda.py`) usa o nome
configurado em `config.py`: se alguém mudar o nome para um que a guarda não bloqueia, o teste falha.

## Consequências

- Fecha o caminho direto (`cat`, `type`, `Get-Content`, `cp`) até a chave.
- Continua valendo o limite honesto da ADR-0021: o arquivo é lido pelo mesmo usuário do
  Windows. Um comando disfarçado (ex.: montar o nome em pedaços) ainda passaria pela guarda,
  porque bloqueio por texto nunca é completo (ADR-0012). A proteção definitiva é o container
  do portão na Etapa 7.

## Explicação para a pessoa usuária

Pense na chave de aprovação como a chave do cofre. Ela estava numa gaveta com etiqueta
"portao.env". O porteiro (a guarda) tinha ordem de barrar gavetas cujo nome **começa** com
".env", então essa passava. Em vez de esperar você reescrever a ordem do porteiro, trocamos
a etiqueta para ".env.portao", que ele já barra. Você só precisa rodar o `configurar.ps1`
uma vez: ele troca a etiqueta sozinho.
