# Banco de dados

O PostgreSQL roda no Docker, só no seu computador (`127.0.0.1`). Ele guarda as vagas vistas, para reconhecer repetidas e manter o histórico. **Não guarda dados pessoais seus**: perfil e CVs entram na Etapa 3, cifrados.

```mermaid
flowchart LR
    C[coletar] -->|chaves já vistas| R[(tabela vagas)]
    C -->|busca só descrições novas| API[api.inhire.app]
    C -->|filtros| F{passou?}
    F --> R
    R -->|vagas que sumiram do site| I[ativa = falso]
```

## Tabela `vagas`

| Coluna                                                                                | O que guarda                                                             |
| ------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| `chave_unica`                                                                         | Identificador sem repetição (fonte + id da vaga)                         |
| `fonte`, `id_externo`, `titulo`, `empresa`, `local`, `modalidade`, `descricao`, `url` | Dados públicos da vaga                                                   |
| `primeira_vez_em` / `ultima_vez_em`                                                   | Quando a vaga apareceu e quando foi vista pela última vez                |
| `ativa`                                                                               | Falso quando a vaga sai do site (não é apagada: vira histórico)          |
| `passou_filtro` / `motivo_descarte`                                                   | Resultado dos seus critérios naquele dia                                 |
| `nota_ats` / `analise_ats` (cifrada) / `versao_perfil` / `analisado_em`               | Análise ATS (ADR-0014)                                                   |
| `alertado_em`                                                                         | Quando o Telegram avisou da vaga; cada vaga é avisada uma vez (ADR-0020) |
| `sinais_suspeitos` / `trecho_suspeito`                                                | Vaga suspeita e o trecho onde o sinal apareceu (ADR-0018)                |

## Tabela `bilhetes_usados` (ADR-0021)

Cada autorização usada vira uma linha. Serve para o bilhete valer uma vez só (mesmo com dois
programas ao mesmo tempo) e como trilha de auditoria.

| Coluna                     | O que guarda                                       |
| -------------------------- | -------------------------------------------------- |
| `nonce`                    | Número único do bilhete; repetido, o banco recusa  |
| `emitido_em` / `expira_em` | Quando a pessoa usuária aprovou e até quando valia |
| `usado_em`                 | Quando o Candidator usou                           |
| `resultado`                | `enviado` ou `falhou`, gravado uma vez             |
| `detalhes` (cifrada)       | Ação, vaga e impressão digital do pacote aprovado  |

## Comandos

```powershell
docker compose up -d banco                  # liga o banco
python -m agente_vagas banco atualizar      # cria/atualiza as tabelas (o coletar também faz isso)
python -m agente_vagas coletar              # busca, filtra e grava
python -m agente_vagas vagas                # lista as vagas ativas que passaram no filtro
```

## Mudando a estrutura (para quem programa)

1. Altere `src/agente_vagas/banco/modelos.py`.
2. Crie um arquivo novo em `src/agente_vagas/banco/migracoes/versions/` (copie o `0001` como modelo, com `revision` e `down_revision` corretos).
3. O teste `test_migracao_cria_as_mesmas_colunas_do_modelo` falha se modelo e migração divergirem.

## Testes

Os testes do banco rodam em SQLite temporário no seu computador e também em PostgreSQL de verdade no CI (Linux).
