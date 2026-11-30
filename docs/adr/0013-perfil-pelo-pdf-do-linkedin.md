# ADR-0013: Ler o PDF do perfil do LinkedIn como plano B do export

- **Status:** Aceito
- **Data:** 2026-11-28
- **Decidido por:** a pessoa usuária (com sugestão da IA)

## Contexto

O LinkedIn mandou só o arquivo parcial do export (perfil, convites e registro), sem
experiências nem formação. O completo pode demorar ou não chegar. A pessoa usuária escolheu
usar o PDF do perfil ("Mais > Salvar em PDF"), que a regra 2 já permitia.

## Opções consideradas

| Opção                        | Prós                                  | Contras                                                 |
| ---------------------------- | ------------------------------------- | ------------------------------------------------------- |
| A. Esperar o export completo | Dados estruturados (CSV)              | Pode demorar dias                                       |
| B. Ler o PDF com `pypdf`     | Imediato, local, biblioteca só Python | Texto corrido: a leitura é por padrões e pode errar     |
| C. Mandar o PDF para uma IA  | Entende qualquer formato              | Envia a carreira inteira para fora do computador; custo |

## Decisão

Opção B, com o export tendo prioridade.

- Nova dependência `pypdf` (só Python, com hash no lock, auditada pelo `pip-audit`).
- `perfil importar` usa o `.zip` e o `.pdf` mais novos de `exports/`. O PDF só preenche o
  que o export não trouxe (experiências, formação, competências, idiomas, certificações,
  resumo). Contatos e nome vêm só do export.
- Seções reconhecidas pelos títulos em português e inglês; experiências pelas linhas
  de data; cargos na mesma empresa pela linha de duração total ("3 anos 2 meses").
- Limites: 10 MB, 30 páginas, PDF com senha recusado, texto passa por `limpar`.
- `perfil diagnosticar` mostra só as seções achadas e as contagens de linhas.

## Consequências

- A leitura por padrões pode trocar uma empresa por uma linha de descrição em perfis
  com formatação incomum. Por isso o comando pede para conferir com `perfil ver`
  (regra 4) e o diagnóstico ajuda a corrigir sem expor dados.
- Quando o export completo chegar, basta importar de novo: o CSV passa a valer.

## Explicação para a pessoa usuária

O export é uma planilha arrumada; o PDF é um texto impresso. O agente lê o PDF como
você leria: procura os títulos "Experiência" e "Formação acadêmica" e, dentro deles,
as linhas com datas para saber onde começa cada emprego. Funciona bem no formato
padrão do LinkedIn, mas por isso você confere o resultado antes de usarmos nos CVs.
