# ADR-0011: Perfil-mestre cifrado a partir do export do LinkedIn e do GitHub

- **Status:** Aceito
- **Data:** 2026-11-28
- **Decidido por:** a pessoa usuária (com sugestão da IA)

## Contexto

A análise ATS (Etapa 4) e os CVs (Etapa 5) precisam de uma fonte de verdade sobre a
carreira da pessoa usuária (regra 4: nada inventado). Esses dados são pessoais e não podem ir
para o Git, para a memória nem para logs (regra 2). O LinkedIn não pode ser acessado
por robô: só o export oficial (`.zip`) que a pessoa usuária baixa.

## Opções consideradas

| Opção                                          | Prós                                 | Contras                                                  |
| ---------------------------------------------- | ------------------------------------ | -------------------------------------------------------- |
| A. Perfil cifrado em `dados/perfil.enc`        | Simples, local, ilegível sem a chave | Precisa do comando `perfil ver` para ler                 |
| B. Perfil no PostgreSQL                        | Junto com as vagas                   | Mais estrutura para um único registro; banco opcional    |
| C. Resumo em `memoria/perfil-resumo.md` no Git | Fácil para a IA ler                  | Carreira inteira no GitHub, mesmo em repositório privado |

## Decisão

Opção A.

- `python -m agente_vagas perfil importar` lê o `.zip` mais novo de `exports/` **direto da
  memória** (nada é descompactado no disco), só de uma lista fixa de arquivos do perfil
  (perfil, contatos, experiências, formação, competências, certificações, idiomas,
  projetos, cursos). Mensagens e conexões do export são ignoradas.
- Cada arquivo tem limite de 10 MB, medido ao descompactar (contra bomba de ZIP), e todo
  texto passa por `limpar` (sem caracteres de controle).
- O GitHub é lido pela API oficial, só em `api.github.com` (lista do agente `perfil`),
  com o usuário validado e sem forks (projeto de outra pessoa não é experiência dela).
  O token é opcional. Se o GitHub falhar, o perfil é salvo só com o LinkedIn.
- O perfil é gravado cifrado com Fernet (`CHAVE_CRIPTOGRAFIA`), de forma atômica e com
  permissão só do dono.
- `perfil ver` mostra o perfil no terminal **sem os contatos** (só a contagem).
- O bloco `memoria/perfil-resumo.md` planejado deixa de existir: a memória versionada não
  guarda a carreira da pessoa usuária. Agentes leem o perfil decifrando na hora.

## Consequências

- Perder a `CHAVE_CRIPTOGRAFIA` significa importar de novo (o `.zip` refaz o perfil).
- O `.zip` em `exports/` não é cifrado: o comando lembra a pessoa usuária de que pode apagá-lo.
- Na Etapa 4, enviar à IA só as partes necessárias do perfil, nunca os contatos.

## Explicação para a pessoa usuária

Pense num cofre com uma ficha da sua carreira. O agente abre o envelope do LinkedIn em
cima da mesa (sem espalhar o conteúdo pela casa), copia só as páginas de carreira,
junta a lista dos seus projetos do GitHub e tranca a ficha no cofre. A chave fica no
seu `.env`. Quem copiar o arquivo do cofre vê só letras embaralhadas.
