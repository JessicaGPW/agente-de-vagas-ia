# Roda as mesmas verificações do GitHub (CI) no seu computador.
# Para no primeiro erro e devolve código de saída 1, para nunca dizer "Tudo certo" com falha.
$ErrorActionPreference = "Stop"
$py = ".\.venv\Scripts\python.exe"

function Etapa([string]$nome, [string[]]$argumentos) {
    Write-Host "$nome..." -ForegroundColor Cyan
    & $py @argumentos
    # Programas externos não disparam $ErrorActionPreference; é preciso olhar o código de saída.
    if ($LASTEXITCODE -ne 0) {
        Write-Host "FALHOU: $nome (código $LASTEXITCODE). Corrija antes de fazer commit." -ForegroundColor Red
        exit 1
    }
}

Etapa "Estilo e erros comuns (ruff)"   @("-m", "ruff", "check", ".")
Etapa "Formatação (ruff format)"       @("-m", "ruff", "format", "--check", ".")
Etapa "Tipos (mypy)"                   @("-m", "mypy", "src")
Etapa "Segurança do código (bandit)"   @("-m", "bandit", "-q", "-c", "pyproject.toml", "-r", "src")
Write-Host "Formatação de Markdown/JSON/YAML (Prettier)..." -ForegroundColor Cyan
npx --yes prettier@3.8.1 --check .
if ($LASTEXITCODE -ne 0) {
    Write-Host "FALHOU: Prettier. Rode: npx prettier@3.8.1 --write ." -ForegroundColor Red
    exit 1
}
Etapa "Testes (pytest)"                @("-m", "pytest")
Write-Host "Tudo certo." -ForegroundColor Green
