# Glossário

| Termo                    | Explicação simples                                                                                                |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| Agente                   | Um programa com IA que faz uma tarefa específica, como um funcionário com uma função só.                          |
| ATS                      | Applicant Tracking System: o sistema que empresas usam para filtrar currículos por palavras-chave e critérios.    |
| ADR                      | Registro de Decisão de Arquitetura: um arquivo curto que guarda o que decidimos, por quê e o que descartamos.     |
| Token                    | Pedaço de texto que o modelo lê ou escreve; é a unidade de custo da IA.                                           |
| Prompt injection         | Texto malicioso escondido (por exemplo, numa vaga) que tenta dar ordens à IA.                                     |
| Mínimo privilégio        | Cada parte do sistema só recebe o acesso estritamente necessário.                                                 |
| Container (Docker)       | Uma "caixa" isolada onde o programa roda sem mexer no resto do computador.                                        |
| Scraping                 | Ler um site automaticamente com um robô.                                                                          |
| Segredo                  | Senha, chave de API ou token; nunca vai para o código.                                                            |
| Ambiente virtual (.venv) | Pasta com as bibliotecas só deste projeto, para não misturar com outros.                                          |
| pre-commit               | Verificações que rodam sozinhas antes de cada commit e barram problemas.                                          |
| CI                       | Integração Contínua: o GitHub roda testes e verificações em cada mudança.                                         |
| Lint                     | Verificação automática de estilo e erros comuns no código.                                                        |
| Fernet                   | Formato de criptografia que cifra e detecta se o dado foi alterado.                                               |
| HMAC                     | Assinatura digital com chave secreta; prova que o bilhete não foi falsificado.                                    |
| Dependabot               | Robô do GitHub que avisa e propõe atualização de bibliotecas com falhas.                                          |
| Pull request             | Pedido para juntar uma mudança na `main`, revisado antes de entrar.                                               |
| Refinamento              | Filtro novo sugerido pelo agente; só vale depois que a pessoa usuária aprova.                                     |
| Migração                 | Arquivo que descreve uma mudança na estrutura do banco, aplicado em ordem.                                        |
| ORM (SQLAlchemy)         | Biblioteca que deixa o Python falar com o banco usando classes em vez de SQL puro.                                |
| Prettier                 | Formatador automático para Markdown, JSON e YAML. Para Python usamos o ruff.                                      |
| Ed25519                  | Assinatura com par de chaves: a privada assina, a pública só confere. Quem tem a pública não consegue falsificar. |
| Chave pública / privada  | Como assinatura e cópia autenticada: todos comparam com a cópia, só a dona assina.                                |
| SSRF                     | Enganar um programa para ele acessar um endereço que não deveria (ex.: rede interna).                             |
| Cadeia de fornecimento   | Tudo que o projeto usa de terceiros (bibliotecas, ações do CI); se um deles for adulterado, o projeto é atingido. |
| Lock com hash            | Lista de bibliotecas com versão exata e "impressão digital"; pacote trocado não instala.                          |
| SHA (no CI)              | Código exato de uma versão no GitHub; diferente da etiqueta, não pode ser movido.                                 |
| Sequência de escape      | Caracteres invisíveis que dão ordens ao terminal (apagar tela, mudar cor, criar link).                            |
| Traceback                | O "rastro" que o Python mostra quando dá erro, com o caminho até a linha que falhou.                              |
| Atômico                  | Operação feita de uma vez só, sem brecha para outra execução entrar no meio.                                      |
| Perfil-mestre            | Ficha cifrada da sua carreira (LinkedIn + GitHub); única fonte de verdade para CVs.                               |
| Bomba de ZIP             | ZIP pequeno que vira gigabytes ao descompactar, para travar o computador.                                         |
| BitLocker                | Criptografia do disco do Windows; protege os arquivos se o notebook for roubado.                                  |
| Hook (gancho)            | Programa que o Claude Code roda automaticamente antes ou depois de cada ação do agente; pode bloquear a ação.     |
| Permissão negada (deny)  | Regra no `.claude/settings.json` que faz o próprio Claude Code recusar uma ação, como ler o `.env`.               |
| Falha fechada / aberta   | Quando algo dá erro: "fechada" bloqueia por segurança; "aberta" deixa passar.                                     |
| DOCX                     | Formato do Word. Dá para abrir, editar e depois salvar como PDF.                                                  |
| Layout de uma coluna     | CV com o texto de cima para baixo, sem tabelas nem caixas lado a lado; é o que os sistemas ATS leem melhor.       |
| Agendador de Tarefas     | Programa do Windows que roda um comando sozinho num horário, como um despertador para o computador.               |
| launchd e cron           | Os "Agendadores de Tarefas" do macOS (`launchd`) e do Linux (`cron`).                                             |
| Homebrew                 | Instalador de programas do macOS pelo Terminal, como o `winget` do Windows.                                       |
| chmod                    | Comando do macOS e do Linux que define quem pode ler um arquivo; `chmod 600` deixa só o dono ler e gravar.        |
| Bot do Telegram          | Conta automática do Telegram, criada no @BotFather, que o projeto usa para mandar mensagens só para você.         |
| Pasta-ponte              | Pasta combinada onde um projeto deixa um arquivo para outro ler, sem um abrir o banco do outro.                   |
| Esquema                  | A forma combinada de um arquivo: quais campos existem e o que cada um aceita; o que foge dela é recusado.         |
