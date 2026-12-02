#!/usr/bin/env bash
# Roda a rotina diária (Etapa 6, ADR-0020), equivalente ao rodar-rotina.ps1. Chamado pelo
# launchd (macOS) ou pelo cron (Linux), veja agendar-rotina.sh, mas também roda à mão:
#   ./scripts/rodar-rotina.sh
# A saída vai para dados/logs/rotina-AAAA-MM.log (pasta protegida, fora do Git).
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
umask 077
# O launchd e o cron começam com um PATH mínimo: inclui onde o Homebrew e o Docker instalam.
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
py=.venv/bin/python
pasta_logs=dados/logs
mkdir -p "$pasta_logs"
registro="$pasta_logs/rotina-$(date +%Y-%m).log"

# O banco roda no Docker: liga o container se o Docker estiver instalado e aberto.
if command -v docker >/dev/null 2>&1; then
    docker compose up -d banco >>"$registro" 2>&1
    sleep 5
fi

echo "==== $(date '+%Y-%m-%d %H:%M') ====" >>"$registro"
export PYTHONIOENCODING=utf-8
"$py" -m agente_vagas rotina >>"$registro" 2>&1
