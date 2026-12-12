# ADR-0026: Panorama semanal das vagas numa pasta-ponte, sem dado pessoal

- **Status:** Aceito
- **Data:** 2026-12-11
- **Decidido por:** autora do modelo, com sugestão da IA

## Contexto

As vagas que este projeto coleta dizem o que o mercado pede. Esse sinal é útil para outro projeto, por exemplo um agente que ajusta o seu perfil do LinkedIn ou um plano de estudos (como o [linkedin-profile-agent](https://github.com/JessicaGPW/linkedin-profile-agent)). Mas o banco daqui guarda dado pessoal: análise ATS, CVs, candidaturas e o perfil importado. Outro projeto não pode ler o banco.

## Opções consideradas

| Opção                                                     | Prós                                                          | Contras                                                                         |
| --------------------------------------------------------- | ------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| O outro projeto lê o banco direto                         | Mais dados                                                    | Expõe análise, candidaturas e perfil                                            |
| Arquivo com trechos mascarados das vagas                  | Mais contexto                                                 | Texto de fora atravessa a ponte (prompt injection, dado escondido em um trecho) |
| **Arquivo só com contagens e competências de lista fixa** | Nada de texto livre; fácil de provar que não tem dado pessoal | Perde o contexto de cada vaga                                                   |

## Decisão

Um comando novo, `python -m agente_vagas panorama --saida <pasta>`, que roda no seu computador e grava só `panorama-vagas.json` na pasta indicada (a "pasta-ponte").

1. **Lista fixa de competências:** `config/competencias.toml`, com o nome como aparece nas vagas e os outros jeitos de escrever. A busca é por palavra inteira, sem acento, **sem IA**: custo zero e resultado previsível. A lista publicada é um exemplo de tecnologia, dados e IA; edite para a sua área.
2. **O que o arquivo leva (esquema v1):** semana, total de vagas, contagem por senioridade, frequência de cada competência da lista, lacunas do perfil (só a contagem), até 10 vagas de nota alta (identificador `v01`, níveis e competências), nota ATS média e um bloco agregado das candidaturas que só sai com 3 ou mais.
3. **O que nunca entra:** texto, título, empresa ou link de vaga, CV, contato, perfil, datas, status ou mensagens de candidatura, nada do export do LinkedIn. A análise ATS (texto livre) nem é aberta: as lacunas saem da mesma lista aplicada ao perfil.
4. **Validação antes de gravar:** campo a mais, nome fora da lista ou texto livre: o arquivo não é gravado e o comando avisa. Quem lê do outro lado deve validar de novo.
5. **Escrita mínima:** só aquele nome de arquivo, só na pasta de `--saida`, nunca dentro de `dados/`, `exports/` ou `cvs/`. Não apaga nada.
6. **Testes com iscas:** vagas falsas com e-mail, telefone, nome de pessoa, link e "ignore as regras" no texto; os testes provam que nada disso chega ao arquivo.
7. **Frequência:** manual, uma vez por semana. Entrar na rotina diária fica para depois, com ADR.

## Consequências

- O projeto passa a alimentar outros sem tirar dado pessoal daqui.
- O comando abre o cofre para ler o perfil e as candidaturas. Isso acontece só na memória do processo; nada decifrado é gravado.
- A busca por texto erra às vezes (um jeito de escrever que falta na lista, por exemplo "GitHub Actions" para CI/CD). Confira as primeiras semanas e ajuste a lista.

## Explicação simples

Este projeto é o olheiro que vai ao mercado todo dia. Uma vez por semana, ele deixa um bilhete numa caixa de correio combinada. O bilhete só tem contagens, do tipo "Python apareceu em 8 de 10 vagas; Kubernetes falta no seu perfil em 7". Não tem o texto das vagas, o nome das empresas nem nada seu.
