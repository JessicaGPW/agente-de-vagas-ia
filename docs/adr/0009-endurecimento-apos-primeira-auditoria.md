# ADR-0009: Endurecimento após a primeira auditoria de segurança

- **Status:** Proposto (vira Aceito quando a pessoa usuária aprovar o pull request)
- **Data:** 2026-11-28
- **Decidido por:** a pessoa usuária (com sugestão da IA)
- **Relatório:** primeira auditoria do projeto original (o relatório não vem no modelo; o roteiro está em [docs/auditorias/ROTEIRO.md](../auditorias/ROTEIRO.md))
- **Atualizado por:** [ADR-0021](0021-aprovacao-presa-ao-conteudo-e-chave-separada.md) (validade máxima agora 24 h, bilhete preso ao conteúdo, bilhetes no banco, chave privada em `portao.env`, depois `.env.portao` pela ADR-0022)

## Contexto

Antes de o export do LinkedIn entrar no projeto, a pessoa usuária pediu uma auditoria como "hacker ético".
A auditoria achou 1 problema Alto (latente), 6 Médios e 2 Baixos. Este ADR registra as decisões que mudam o projeto.

## Opções consideradas

| Tema                 | Opção                                                  | Prós                             | Contras                                             |
| -------------------- | ------------------------------------------------------ | -------------------------------- | --------------------------------------------------- |
| Bilhete de aprovação | Manter HMAC                                            | Simples                          | Quem confere também consegue fabricar               |
|                      | **Ed25519 (par de chaves)**                            | Conferir não dá poder de assinar | Duas chaves no `.env` em vez de uma                 |
| Dependências         | Manter `>=` no pyproject                               | Atualiza sozinho                 | Instala sem perceber uma versão adulterada          |
|                      | **Lock com hash (`uv pip compile --generate-hashes`)** | Pacote adulterado é recusado     | Atualizar exige rodar um comando (Dependabot ajuda) |
| Texto de vaga        | Confiar no modelo                                      | Nada a fazer                     | A regra 2 fica só no papel                          |
|                      | **Limpar + detectar + embrulhar**                      | Regra 2 vira código e teste      | Detecção por palavras nunca é completa              |

## Decisão

1. **Autorização em Ed25519.** `CHAVE_AUTORIZACAO_PRIVADA` só para o portão de aprovação; `CHAVE_AUTORIZACAO_PUBLICA` para quem confere. Ações em lista fechada, validade máxima de 72 h checada também na validação, registro de uso atômico (`consumir`).
2. **Texto externo** passa por `seguranca/texto_externo.py`: limpeza de caracteres de controle e invisíveis em todo conector; detecção de manipulação avisada no `coletar`; na Etapa 4 todo texto de vaga vai à IA por `embrulhar_para_ia`, e a IA que lê vagas não recebe ferramentas, internet livre nem a chave privada.
3. **Logs** mascarados na linha inteira, inclusive traceback.
4. **Rede:** só porta 443, `trust_env=False`, respostas até 5 MB.
5. **Computador:** `verificar` alerta pasta de nuvem e permissões; `configurar.ps1` protege `.env`, `dados/`, `exports/`, `cvs/` a cada execução.
6. **Cadeia de fornecimento:** `requirements.txt`/`requirements-dev.txt` com hash, instalação com `--require-hashes` (Windows, CI, Docker); ações do CI e hooks do pre-commit fixados por SHA; checksum do gitleaks.

## Consequências

- A pessoa usuária roda `configurar.ps1` de novo uma vez (gera o par de chaves e remove a chave antiga).
- Adicionar biblioteca nova: editar o `pyproject.toml` **e** regerar os locks (comando no topo dos arquivos). Um teste falha se esquecer.
- **Obrigatório na Etapa 6/7:** cada agente em container próprio; só o portão de aprovação recebe a chave privada; registro de bilhetes no banco com coluna UNIQUE.

## Explicação para a pessoa usuária

O bilhete antigo era como um carimbo: quem tinha o carimbo para conferir também podia carimbar. Agora é como uma assinatura sua: todo mundo consegue comparar com a sua assinatura de referência (chave pública), mas só você consegue assinar (chave privada). E as bibliotecas agora vêm com "lacre": se alguém trocar o conteúdo da caixa no caminho, o lacre não bate e a instalação para.
