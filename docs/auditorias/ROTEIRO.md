# Roteiro da auditoria de segurança quinzenal (REGRAS.md, regra 14)

> Seguido pela tarefa agendada (dias 1 e 16 de cada mês) e por qualquer agente que for auditar.
> Resultado: um relatório `docs/auditorias/AAAA-MM-DD.md` e um pull request com as correções.

## Honestidade antes de tudo

Nenhuma auditoria prova que um sistema é impossível de invadir. O que ela faz é procurar
os buracos conhecidos, fechar os mais perigosos e deixar registrado o risco que sobrou.
O critério de parada é: **nenhum achado de severidade Alta ou Média em aberto**.
Achados Baixos podem ficar, desde que registrados com o motivo.

```mermaid
flowchart LR
    A[Ler REGRAS + relatório anterior] --> B[Ferramentas automáticas]
    B --> C[Ataques manuais]
    C --> D{Achado Alto ou Médio?}
    D -->|Sim| E[Corrigir + teste que prova o ataque falhando]
    E --> B
    D -->|Não| F[Relatório + PR + memória]
```

## Passo 1: ferramentas automáticas (todas devem passar)

```bash
python -m ruff check . && python -m ruff format --check .
python -m mypy src
python -m bandit -q -c pyproject.toml -r src
python -m pytest
python -m pip_audit --require-hashes --disable-pip -r requirements-dev.txt
gitleaks detect --source . --redact          # histórico inteiro do Git
```

Se `pip_audit` acusar falha numa biblioteca: atualizar a versão no lock
(`uv pip compile ... --upgrade-package NOME`, comando completo no topo de `requirements*.txt`).

## Passo 2: ataques manuais (checklist)

| #   | Área             | Pergunta do atacante                                                                                                                      | Onde olhar                                                                                                     |
| --- | ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| 1   | Dados pessoais   | Algum dado pessoal chega a log, commit, memória, terminal ou banco sem cifra?                                                             | `seguranca/logs.py`, `cripto.py`, código novo desde a última auditoria                                         |
| 2   | Segredos         | Alguma chave apareceu no código, no histórico ou fora do `.env`?                                                                          | gitleaks, `git log -p`                                                                                         |
| 3   | Texto de fora    | Título/descrição de vaga pode mandar na IA, apagar o terminal ou quebrar o programa?                                                      | `seguranca/texto_externo.py`, conectores, prompts da IA                                                        |
| 4   | Rede             | Dá para fazer um agente acessar domínio fora da lista (redirecionamento, porta, `@`, IP)?                                                 | `seguranca/rede.py`, `config/dominios_permitidos.toml`                                                         |
| 5   | Aprovação        | Dá para fabricar, reaproveitar (inclusive em outro processo), trocar a vaga ou o conteúdo, ou estender a validade além de 24 h?           | `autorizacao.py`, `banco/bilhetes.py`; a chave privada só em `.env.portao`, e a guarda a bloqueia no terminal? |
| 6   | Banco            | Existe SQL montado com texto (f-string, `text()` com variável)?                                                                           | `grep -rn "text(\|execute(f" src`                                                                              |
| 7   | Dependências     | Lock com hash em dia? Ação do CI sem SHA? Imagem Docker desatualizada?                                                                    | `requirements*.txt`, `.github/`, `Dockerfile`                                                                  |
| 8   | Computador       | Projeto em pasta de nuvem? `.env`/`exports/` legíveis por outros?                                                                         | `python -m agente_vagas verificar`                                                                             |
| 9   | Docker           | Container como root, porta aberta para a rede, segredo dentro da imagem?                                                                  | `Dockerfile`, `docker-compose.yml`, `.dockerignore`                                                            |
| 10  | Código novo      | O que mudou desde a última auditoria abre algum caminho novo?                                                                             | `git log --since`                                                                                              |
| 11  | Guarda do agente | Um agente enganado consegue ler `.env`/`exports/`, enviar dados para fora ou desligar a guarda? Tente contornar `.claude/hooks/guarda.py` | `tests/test_guarda.py`, `.claude/settings.json`                                                                |

Para cada ataque que funcionar: escrever primeiro um **teste que reproduz o ataque**, depois
corrigir até o teste passar. Assim o buraco não volta sem alguém perceber.

## Passo 3: severidade

| Severidade | Quando                                                                                                |
| ---------- | ----------------------------------------------------------------------------------------------------- |
| Alta       | Vaza dado pessoal ou segredo, ou permite ação externa sem a pessoa usuária aprovar.                   |
| Média      | Facilita um ataque Alto, derruba a coleta de propósito, ou falta um controle que a REGRAS.md promete. |
| Baixa      | Exige que o atacante já tenha muito acesso, ou o impacto é pequeno.                                   |

## Passo 4: entregar

1. `docs/auditorias/AAAA-MM-DD.md` com achados, correções e riscos aceitos, em linguagem simples.
2. ADR se alguma decisão mudou.
3. Pull request para a pessoa usuária revisar (nunca direto na `main`).
4. Atualizar `memoria/estado-atual.md` com a data da auditoria e a próxima.
