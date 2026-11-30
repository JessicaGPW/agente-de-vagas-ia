# ADR-0015: OpenRouter como alternativa à Anthropic na análise ATS

- **Status:** Aceito
- **Data:** 2026-11-29
- **Decidido por:** a pessoa usuária (com sugestão da IA)

## Contexto

A pessoa usuária já tem crédito no OpenRouter e quer usá-lo na análise ATS, pelo menos por
agora, para não gastar com uma conta nova na Anthropic. O OpenRouter é um
intermediário: recebe o pedido e o repassa ao modelo escolhido. Ou seja, a carreira
da pessoa usuária (sem contatos) passa por mais uma empresa.

## Opções consideradas

| Opção                                           | Prós                                             | Contras                                              |
| ----------------------------------------------- | ------------------------------------------------ | ---------------------------------------------------- |
| A. Só Anthropic direto                          | Um intermediário a menos                         | Exige crédito novo                                   |
| B. OpenRouter, qualquer modelo                  | Usa o crédito existente                          | Dados podem ir a provedores com outras regras de uso |
| C. OpenRouter, só modelos Claude e sem retenção | Usa o crédito; mesma política de dados do modelo | Um intermediário a mais                              |

## Decisão

Opção C, mantendo a Anthropic direta como opção (A).

- `OPENROUTER_API_KEY` no `.env`. Com as duas chaves, usa a Anthropic; com só a do
  OpenRouter, usa o OpenRouter. `PROVEDOR_ANALISE` força um dos dois.
- `openrouter.ai` entra na lista do agente `analista_ats` (e só dele).
- Só modelos `anthropic/...` são aceitos em `MODELO_ANALISE_OPENROUTER`
  (padrão `anthropic/claude-haiku-5.5`); outro valor impede o programa de iniciar.
- Cada pedido vai com `provider.data_collection = deny`: o OpenRouter só usa
  provedores que não guardam nem treinam com os dados.
- Continua valendo tudo da ADR-0014: só a carreira vai (sem contatos), vaga
  embrulhada como dado, resposta em formato fixo e validada, análise cifrada no banco.
- A resposta tem limite de 5 MB e só HTTPS para `openrouter.ai`.
- A chave `sk-or-...` é mascarada nos logs e o gitleaks tem regra para ela
  (`.gitleaks.toml`), no pre-commit e no CI.

## Pendente (feito pela pessoa usuária, fora do agente)

1. No site do OpenRouter, em **Settings > Privacy**: desligar o uso de dados para
   treino e o registro de prompts, e ligar "Zero Data Retention" se disponível.
2. Criar a chave com **limite de crédito** (ex.: US$ 2), para um vazamento não esvaziar a conta.
3. Guarda do agente (`.claude/hooks/guarda.py`, ADR-0012): a guarda impede o próprio
   agente de mudá-la. Proposta para a pessoa usuária aplicar: bloquear comandos que mostram
   variáveis de chave, com o motivo "mostrar uma chave no terminal pode vazá-la" e o padrão
   `(?:\$env:|\$\{?|%)\w*(?:API_KEY|TOKEN|SECRET|PASSWORD|CHAVE)\w*`.

## Consequências

- Mais uma empresa vê a carreira da pessoa usuária (nunca os contatos).
- O preço no OpenRouter pode ter taxa própria: o custo mostrado é estimativa.
- Para voltar a usar só a Anthropic, basta apagar `OPENROUTER_API_KEY` do `.env`
  (e, se quiser, tirar `openrouter.ai` da lista de domínios).

## Explicação para a pessoa usuária

É como mandar sua ficha por uma transportadora em vez de entregar em mãos. A ficha
vai sem nome e sem telefone, num envelope com o aviso "não guardar", e só pode ser
entregue ao mesmo destinatário de antes (um modelo Claude). Se a transportadora
tentar entregar em outro lugar, o programa recusa.
