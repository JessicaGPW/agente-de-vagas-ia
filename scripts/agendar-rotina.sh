#!/usr/bin/env bash
# Agenda a rotina diária no macOS (launchd) ou no Linux (cron). Equivalente ao
# agendar-rotina.ps1 (Etapa 6, ADR-0020 e ADR-0024).
#   ./scripts/agendar-rotina.sh               # todo dia às 15h
#   ./scripts/agendar-rotina.sh --hora 8:30   # outro horário
#   ./scripts/agendar-rotina.sh --remover     # tira o agendamento
# Roda com o seu usuário, sem sudo. No macOS, se o Mac estiver dormindo no horário, a rotina
# roda quando ele acordar. Desligado, ela espera o dia seguinte (no Linux, o cron também).
set -euo pipefail
nome="agente-vagas-rotina"
hora="15:00"
remover=false
while [ $# -gt 0 ]; do
    case "$1" in
        --hora)
            hora="${2:-}"
            shift 2
            ;;
        --remover)
            remover=true
            shift
            ;;
        *)
            echo "Uso: $0 [--hora HH:MM] [--remover]" >&2
            exit 2
            ;;
    esac
done
if ! [[ "$hora" =~ ^([01]?[0-9]|2[0-3]):[0-5][0-9]$ ]]; then
    echo "Horário inválido: '$hora'. Use HH:MM, por exemplo 8:30 ou 15:00." >&2
    exit 2
fi
h=$((10#${hora%%:*}))
m=$((10#${hora##*:}))
projeto="$(cd "$(dirname "$0")/.." && pwd)"
script="$projeto/scripts/rodar-rotina.sh"

agendar_macos() {
    local rotulo="com.$nome"
    local plist="$HOME/Library/LaunchAgents/$rotulo.plist"
    launchctl bootout "gui/$(id -u)/$rotulo" 2>/dev/null || true
    if [ "$remover" = true ]; then
        rm -f "$plist"
        printf '\033[32mAgendamento removido.\033[0m\n'
        return
    fi
    # Caminho dentro de XML: escapa &, < e >.
    local caminho
    caminho=$(printf '%s' "$script" | sed -e 's/&/\&amp;/g' -e 's/</\&lt;/g' -e 's/>/\&gt;/g')
    mkdir -p "$(dirname "$plist")"
    cat >"$plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key><string>$rotulo</string>
    <key>ProgramArguments</key>
    <array><string>/bin/bash</string><string>$caminho</string></array>
    <key>StartCalendarInterval</key>
    <dict><key>Hour</key><integer>$h</integer><key>Minute</key><integer>$m</integer></dict>
</dict>
</plist>
EOF
    launchctl bootstrap "gui/$(id -u)" "$plist"
    printf '\033[32mRotina agendada todo dia às %s (launchd, %s).\033[0m\n' "$hora" "$rotulo"
    echo "Para testar agora: launchctl kickstart gui/$(id -u)/$rotulo"
}

agendar_linux() {
    local marca="# $nome"
    local atual
    atual=$(crontab -l 2>/dev/null | grep -vF "$marca" || true)
    if [ "$remover" = true ]; then
        printf '%s\n' "$atual" | crontab -
        printf '\033[32mAgendamento removido.\033[0m\n'
        return
    fi
    printf '%s\n%s\n' "$atual" "$m $h * * * /bin/bash '$script' $marca" | sed '/^$/d' | crontab -
    printf '\033[32mRotina agendada todo dia às %s (cron).\033[0m\n' "$hora"
    echo "Para conferir: crontab -l    Para testar agora: $script"
}

case "$(uname -s)" in
    Darwin) agendar_macos ;;
    Linux) agendar_linux ;;
    *)
        printf '%s\n' 'Sistema não suportado por este script. No Windows, use scripts\agendar-rotina.ps1.' >&2
        exit 1
        ;;
esac
