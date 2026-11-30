# ADR-0006: Filtro de critérios fixos antes da análise com IA

- **Status:** Aceito
- **Data:** 2026-11-28
- **Decidido por:** a pessoa usuária (critérios) com sugestão da IA (implementação)

## Contexto

Critérios da pessoa usuária: só vagas **remotas**; excluir **banco de talentos**; excluir vagas que **não exijam graduação**; pretensão de **R$ 7.000**, mas a maioria das vagas não informa salário. Na investigação, 66 das 89 vagas da Radix eram remotas e nenhuma informava salário em campo próprio.

## Opções consideradas

| Opção                                     | Prós                                                    | Contras                                |
| ----------------------------------------- | ------------------------------------------------------- | -------------------------------------- |
| Mandar tudo para a IA decidir             | Entende nuances                                         | Gasta tokens com vagas obviamente fora |
| Regras fixas primeiro, IA só no que sobra | Custo zero para descartes óbvios, previsível e testável | Regras simples erram em casos ambíguos |

## Decisão

`filtros.py` aplica, nesta ordem: termos excluídos no título, modalidade, graduação e salário.

- **Graduação** tem três estados: `exige`, `nao_exige` (ex.: "ensino médio", "jovem aprendiz") e `indefinido`. Só `nao_exige` descarta; `indefinido` segue para o Analista ATS, para não perder vagas boas cuja descrição não fala de formação. Estágio ("estar cursando...") conta como exigindo graduação.
- **Salário** só descarta quando a vaga **informa** um valor em R$ e o maior valor é menor que a pretensão. Sem salário informado, a vaga segue.
- A pretensão é dado pessoal: fica no `.env` (`PRETENSAO_SALARIAL_MINIMA`), nunca no repositório. Os demais critérios ficam em `config/criterios.toml`.

## Consequências

- Só vagas aprovadas no filtro gastarão tokens na Etapa 4.
- O comando `coletar` mostra as aprovadas e quantas foram descartadas por cada motivo, para a pessoa usuária conferir se as regras fazem sentido.

## Explicação para a pessoa usuária

É uma peneira grossa antes da fina. A peneira grossa (regras fixas) tira o que obviamente não serve, de graça. A fina (IA) só olha o que sobrou. Na dúvida, a peneira grossa deixa passar: é melhor a IA olhar uma vaga a mais do que você perder uma boa.

## Atualização (2026-11-28)

A pedido da pessoa usuária, também são excluídos pelo título os **estágios** ("estágio", "estagiário/a") e a seção **Vagas Afirmativas**, que funciona como um cadastro geral, igual ao banco de talentos.
