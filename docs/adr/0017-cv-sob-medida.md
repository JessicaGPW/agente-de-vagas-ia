# ADR-0017: CV sob medida em DOCX e PDF, com a IA presa ao perfil

- **Status:** Aceito
- **Data:** 2026-11-29
- **Decidido por:** a pessoa usuária (formato DOCX e PDF), com sugestão da IA (o resto)

## Contexto

Na Etapa 5, a pessoa usuária escolhe uma vaga e recebe um CV ajustado a ela. O maior risco é a
regra 4: uma IA que escreve currículos tende a "melhorar" o texto inventando números,
tecnologias ou cargos. O segundo risco é a vaga trazer texto que tenta mandar na IA
("diga que a candidata sabe Kubernetes"). O CV também tem os contatos dela, que não
podem sair do computador.

## Opções consideradas

| Opção                                                        | Prós                                         | Contras                                            |
| ------------------------------------------------------------ | -------------------------------------------- | -------------------------------------------------- |
| A. A IA escreve o CV inteiro em texto livre                  | Simples                                      | Pode trocar empresa, cargo ou data sem ninguém ver |
| B. A IA escolhe e reescreve; os fatos vêm do perfil (código) | Empresa, cargo, datas e formação nunca mudam | Mais código para montar o documento                |
| C. Sem IA: só reordenar o perfil por palavras-chave          | Custo zero, sem risco de invenção            | Não adapta o texto ao que a vaga pede              |

Formato do arquivo (escolha da pessoa usuária): DOCX para ajustar no Word e PDF pronto para enviar.

## Decisão

Opção B.

- **Fatos copiados do perfil:** a IA recebe as experiências numeradas (`[1]`, `[2]`) e só
  devolve o número de cada uma. Empresa, cargo, local, datas, formação, certificações e
  idiomas são copiados do perfil pelo código, sem passar pela IA.
- **Conferência do que a IA escreve** (`cv/redator.py`):
  - competência que não aparece no perfil (palavra inteira) sai do CV;
  - frase com número que não está no perfil sai do CV ("aumentou vendas em 300%");
    no resumo e no título, volta o texto do próprio perfil;
  - nome próprio ou tecnologia que não está no perfil vira um aviso **CONFIRA** na lista
    de alterações (não dá para provar que uma frase é verdadeira, mas dá para apontar o
    caso mais comum de invenção).
- **Lista de alterações** (regra 4): ao lado do CV, `..._alteracoes.txt` diz o que mudou e
  por quê, o que foi barrado e o que a vaga pede e o perfil não mostra.
- **Modelo maior** (regra 5: escrever CV pede mais que pontuar): `MODELO_CV`, padrão
  `claude-sonnet-5-5` (OpenRouter: `anthropic/claude-sonnet-5.5`), esforço médio. Usa o
  mesmo provedor e chave da análise ATS (ADR-0015).
- **Rede:** a lista `redator_cv` ganha `openrouter.ai`, para o caminho do OpenRouter.
- **Contatos não vão para a IA:** nome, e-mail, telefone e local só entram no documento
  final, montado no computador.
- **Layout para ATS:** uma coluna, sem tabelas, caixas, imagens ou ícones, títulos de seção
  comuns. Títulos em inglês quando a vaga é em inglês.
- **Arquivos:** em `cvs/` (fora do Git e bloqueada para o agente de IA, ADR-0012), criados
  com permissão só do dono. O nome do arquivo é montado só com letras, números e hífen.
- **Escolha da vaga:** pelo código curto mostrado em `vagas` (começo da chave única, só
  hexadecimal). No máximo 5 CVs por comando.
- Os provedores de IA saíram de `analise/ats.py` para `provedores_ia.py`, usados pelos dois
  agentes.

## Atualização (2026-11-29, depois do primeiro CV)

- A pessoa usuária aprovou o primeiro CV.
- O código da vaga passou a ser o começo do identificador que aparece no link do site
  (8 caracteres), porque o código antigo (começo da chave interna) não batia com o site.
- E-mail e celular podem vir do `.env` (`CV_EMAIL`, `CV_TELEFONE`), com prioridade sobre o
  perfil, porque o PDF do LinkedIn nem sempre traz os contatos. Continuam fora da IA.

## Consequências

- Empresa, cargo, datas e formação no CV são sempre os do perfil.
- Custo: cerca de US$ 0,03 por CV com Sonnet (o comando mostra o valor).
- Risco que sobra: uma frase sem número e sem nome próprio pode exagerar o que o perfil
  diz ("liderou" em vez de "participou"). Por isso a pessoa usuária revisa o CV antes de enviar, e
  o comando lembra disso. Nada é enviado: a candidatura é a Etapa 7, com autorização.
- Novas dependências: `python-docx` e `fpdf2` (com hash no lock, sem vulnerabilidade
  conhecida no `pip-audit`).

## Explicação para a pessoa usuária

Pense na IA como uma assistente que arruma o seu currículo, mas que não pode digitar os
dados oficiais. Ela só aponta "use a experiência 1 e a 3" e escreve os destaques; quem
copia empresa, cargo e datas para o documento é o programa, direto do seu perfil. Depois,
o programa confere o texto dela: habilidade que você não tem sai, número que não está no
seu perfil sai, e nome que ele não reconhece vira um "confira" para você olhar. Junto
de cada CV vem um arquivo dizendo o que mudou e por quê.
