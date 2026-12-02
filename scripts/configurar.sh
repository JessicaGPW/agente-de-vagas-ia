#!/usr/bin/env bash
# Configura o ambiente no macOS e no Linux (equivalente ao configurar.ps1). No Terminal:
#   ./scripts/configurar.sh
# Pode rodar quantas vezes quiser: ele só completa o que falta e corrige permissões.
set -euo pipefail
cd "$(dirname "$0")/.."
# Tudo o que este script cria (.env, .env.portao, pastas de dados) nasce legível só por você.
umask 077

azul() { printf '\033[36m%s\033[0m\n' "$1"; }
verde() { printf '\033[32m%s\033[0m\n' "$1"; }
amarelo() { printf '\033[33m%s\033[0m\n' "$1"; }

# Python 3.12 ou mais novo. "py -3.12" é o lançador do Python no Git Bash do Windows.
criar_venv() {
    local candidato
    for candidato in python3.12 python3 python; do
        if command -v "$candidato" >/dev/null 2>&1 &&
            "$candidato" -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; then
            "$candidato" -m venv .venv
            return
        fi
    done
    if command -v py >/dev/null 2>&1; then
        py -3.12 -m venv .venv
        return
    fi
    echo "Python 3.12 não encontrado. Veja o passo 1 do docs/guia-instalacao.md." >&2
    exit 1
}

# Troca uma linha do .env sem sed -i (que muda entre macOS e Linux) e sem perder a permissão.
trocar_no_env() {
    sed "s|$1|$2|" .env >.env.tmp
    cat .env.tmp >.env
    rm -f .env.tmp
}

case "$(uname -s)" in
    MINGW* | MSYS* | CYGWIN*)
        amarelo "Aviso: no Windows, use .\\scripts\\configurar.ps1. Aqui o chmod não protege o .env."
        ;;
esac

azul "1/5 Criando ambiente virtual (.venv)..."
[ -d .venv ] || criar_venv
if [ -x .venv/bin/python ]; then
    py=.venv/bin/python
else
    py=.venv/Scripts/python.exe # Git Bash no Windows
fi

azul "2/5 Instalando dependências..."
# Versões e hashes travados em requirements-dev.txt (ADR-0009): se um pacote tiver sido
# adulterado, o hash não bate e a instalação para.
"$py" -m pip install --require-hashes -r requirements-dev.txt
"$py" -m pip install --no-deps --no-build-isolation -e .

azul "3/5 Ativando verificações antes de cada commit (pre-commit)..."
"$py" -m pre_commit install

azul "4/5 Criando .env e protegendo pastas de dados pessoais..."
if [ ! -f .env ]; then
    cp .env.exemplo .env
    chave=$("$py" -m agente_vagas gerar-chave)
    senha_banco=$("$py" -c "import secrets; print(secrets.token_urlsafe(24))")
    trocar_no_env "^CHAVE_CRIPTOGRAFIA=.*" "CHAVE_CRIPTOGRAFIA=$chave"
    trocar_no_env "^POSTGRES_PASSWORD=.*" "POSTGRES_PASSWORD=$senha_banco"
    trocar_no_env "TROCAR_SENHA" "$senha_banco"
    verde "   .env criado com chaves aleatórias."
fi
# Par de chaves das autorizações (ADR-0009). A PRIVADA (assina) fica só em .env.portao e a
# PÚBLICA (confere) no .env dos agentes (ADR-0021). Também move a chave de um .env antigo.
# O nome começa com ".env." para a guarda do agente de IA bloquear o arquivo (ADR-0022);
# o nome antigo, portao.env, é renomeado aqui.
if [ -f portao.env ] && [ ! -f .env.portao ]; then
    mv portao.env .env.portao
    verde "   portao.env renomeado para .env.portao (ADR-0022)."
elif [ -f portao.env ]; then
    amarelo "   !! Existem portao.env e .env.portao. Confira qual tem a chave certa e apague o outro."
fi
cabecalho="# Só o portão de aprovação lê este arquivo (ADR-0021/0022). Nunca vai para o Git."
linha_privada=$(grep -m1 -E '^CHAVE_AUTORIZACAO_PRIVADA=[^[:space:]]' .env || true)
tem_portao=false
if [ -f .env.portao ] && grep -qE '^CHAVE_AUTORIZACAO_PRIVADA=[^[:space:]]' .env.portao; then
    tem_portao=true
fi
if [ -n "$linha_privada" ] && [ "$tem_portao" = false ]; then
    printf '%s\n%s\n' "$cabecalho" "$linha_privada" >.env.portao
    tem_portao=true
    verde "   Chave privada de autorização movida do .env para .env.portao."
fi
if [ -n "$linha_privada" ]; then
    grep -v '^CHAVE_AUTORIZACAO_PRIVADA=' .env >.env.tmp || true
    cat .env.tmp >.env
    rm -f .env.tmp
fi
if [ "$tem_portao" = false ]; then
    read -r privada publica <<<"$("$py" -m agente_vagas gerar-chave --tipo autorizacao)"
    printf '%s\n%s\n' "$cabecalho" "CHAVE_AUTORIZACAO_PRIVADA=$privada" >.env.portao
    grep -vE '^CHAVE_AUTORIZACAO(_PRIVADA|_PUBLICA)?=' .env >.env.tmp || true
    echo "CHAVE_AUTORIZACAO_PUBLICA=$publica" >>.env.tmp
    cat .env.tmp >.env
    rm -f .env.tmp
    verde "   Par de chaves de autorização criado (privada em .env.portao, pública no .env)."
fi
# Só o seu usuário pode ler o .env e as pastas com dados pessoais.
# Roda sempre (não só na criação), para corrigir permissões alteradas sem querer.
for arquivo in .env .env.portao; do
    if [ -f "$arquivo" ]; then chmod 600 "$arquivo"; fi
done
for pasta in dados exports cvs; do
    mkdir -p "$pasta"
    chmod 700 "$pasta"
done
verde "   .env, .env.portao, dados/, exports/ e cvs/ acessíveis só pelo seu usuário."

azul "5/5 Conferindo..."
"$py" -m agente_vagas verificar || true
verde "Pronto! Próximo: ./scripts/checar.sh"
