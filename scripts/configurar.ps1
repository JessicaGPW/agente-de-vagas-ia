# Configura o ambiente no Windows. Rode no terminal do VS Code (PowerShell):
#   .\scripts\configurar.ps1
$ErrorActionPreference = "Stop"

Write-Host "1/5 Criando ambiente virtual (.venv)..." -ForegroundColor Cyan
if (-not (Test-Path ".venv")) { py -3.12 -m venv .venv }

Write-Host "2/5 Instalando dependências..." -ForegroundColor Cyan
# Versões e hashes travados em requirements-dev.txt (ADR-0009): se um pacote tiver sido
# adulterado, o hash não bate e a instalação para.
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements-dev.txt
if ($LASTEXITCODE -ne 0) { throw "Falha ao instalar dependências." }
.\.venv\Scripts\python.exe -m pip install --no-deps --no-build-isolation -e .

Write-Host "3/5 Ativando verificações antes de cada commit (pre-commit)..." -ForegroundColor Cyan
.\.venv\Scripts\pre-commit.exe install

Write-Host "4/5 Criando .env e protegendo pastas de dados pessoais..." -ForegroundColor Cyan
$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path ".env")) {
    Copy-Item ".env.exemplo" ".env"
    $chave = & $py -m agente_vagas gerar-chave
    $senhaBanco = & $py -c "import secrets; print(secrets.token_urlsafe(24))"
    (Get-Content ".env") `
        -replace "^CHAVE_CRIPTOGRAFIA=.*", "CHAVE_CRIPTOGRAFIA=$chave" `
        -replace "^POSTGRES_PASSWORD=.*", "POSTGRES_PASSWORD=$senhaBanco" `
        -replace "TROCAR_SENHA", $senhaBanco |
        Set-Content ".env" -Encoding utf8
    Write-Host "   .env criado com chaves aleatórias." -ForegroundColor Green
}
# Par de chaves das autorizações (ADR-0009). Também atualiza um .env antigo.
if (-not (Select-String -Path ".env" -Pattern "^CHAVE_AUTORIZACAO_PRIVADA=\S" -Quiet)) {
    $par = (& $py -m agente_vagas gerar-chave --tipo autorizacao) -split " "
    $linhas = Get-Content ".env" | Where-Object { $_ -notmatch "^CHAVE_AUTORIZACAO(_PRIVADA|_PUBLICA)?=" }
    $linhas += "CHAVE_AUTORIZACAO_PRIVADA=$($par[0])"
    $linhas += "CHAVE_AUTORIZACAO_PUBLICA=$($par[1])"
    $linhas | Set-Content ".env" -Encoding utf8
    Write-Host "   Par de chaves de autorização criado (a antiga CHAVE_AUTORIZACAO foi removida)." -ForegroundColor Green
}
# Só o seu usuário do Windows pode ler o .env e as pastas com dados pessoais.
# Roda sempre (não só na criação), para corrigir permissões alteradas sem querer.
icacls ".env" /inheritance:r /grant:r "$($env:USERNAME):(R,W)" | Out-Null
foreach ($pasta in @("dados", "exports", "cvs")) {
    if (-not (Test-Path $pasta)) { New-Item -ItemType Directory $pasta | Out-Null }
    icacls $pasta /inheritance:r /grant:r "$($env:USERNAME):(OI)(CI)F" | Out-Null
}
Write-Host "   .env, dados\, exports\ e cvs\ acessíveis só pelo seu usuário." -ForegroundColor Green

Write-Host "5/5 Conferindo..." -ForegroundColor Cyan
.\.venv\Scripts\python.exe -m agente_vagas verificar
Write-Host "Pronto! Próximo: .\scripts\checar.ps1" -ForegroundColor Green
