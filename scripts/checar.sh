#!/usr/bin/env bash
# Roda as mesmas verificações do GitHub (CI) no seu computador (equivalente ao checar.ps1).
#   ./scripts/checar.sh
# Para no primeiro erro e devolve código de saída 1, para nunca dizer "Tudo certo" com falha.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
if [ -x .venv/bin/python ]; then
    py=.venv/bin/python
else
    py=.venv/Scripts/python.exe # Git Bash no Windows
fi

etapa() {
    local nome=$1
    shift
    printf '\033[36m%s...\033[0m\n' "$nome"
    if ! "$@"; then
        printf '\033[31mFALHOU: %s. Corrija antes de fazer commit.\033[0m\n' "$nome"
        exit 1
    fi
}

etapa "Estilo e erros comuns (ruff)" "$py" -m ruff check .
etapa "Formatação (ruff format)" "$py" -m ruff format --check .
etapa "Tipos (mypy)" "$py" -m mypy src
etapa "Segurança do código (bandit)" "$py" -m bandit -q -c pyproject.toml -r src
etapa "Formatação de Markdown/JSON/YAML (Prettier; para corrigir: npx prettier@3.8.1 --write .)" \
    npx --yes prettier@3.8.1 --check .
etapa "Testes (pytest)" "$py" -m pytest
printf '\033[32mTudo certo.\033[0m\n'
