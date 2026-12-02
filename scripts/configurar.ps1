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
# Par de chaves das autorizações (ADR-0009). A PRIVADA (assina) fica só em .env.portao e a
# PÚBLICA (confere) no .env dos agentes (ADR-0021). Também move a chave de um .env antigo.
# O nome começa com ".env." para a guarda do agente de IA bloquear o arquivo (ADR-0022);
# o nome antigo, portao.env, é renomeado aqui.
if ((Test-Path "portao.env") -and -not (Test-Path ".env.portao")) {
    Move-Item "portao.env" ".env.portao"
    Write-Host "   portao.env renomeado para .env.portao (ADR-0022)." -ForegroundColor Green
} elseif (Test-Path "portao.env") {
    Write-Host "   !! Existem portao.env e .env.portao. Confira qual tem a chave certa e apague o outro." -ForegroundColor Yellow
}
$linhaPrivada = Get-Content ".env" | Where-Object { $_ -match "^CHAVE_AUTORIZACAO_PRIVADA=\S" } | Select-Object -First 1
$temPortao = (Test-Path ".env.portao") -and (Select-String -Path ".env.portao" -Pattern "^CHAVE_AUTORIZACAO_PRIVADA=\S" -Quiet)
if ($linhaPrivada -and -not $temPortao) {
    @("# Só o portão de aprovação lê este arquivo (ADR-0021/0022). Nunca vai para o Git.", $linhaPrivada) |
        Set-Content ".env.portao" -Encoding utf8
    $temPortao = $true
    Write-Host "   Chave privada de autorização movida do .env para .env.portao." -ForegroundColor Green
}
if ($linhaPrivada) {
    (Get-Content ".env") | Where-Object { $_ -notmatch "^CHAVE_AUTORIZACAO_PRIVADA=" } | Set-Content ".env" -Encoding utf8
}
if (-not $temPortao) {
    $par = (& $py -m agente_vagas gerar-chave --tipo autorizacao) -split " "
    @("# Só o portão de aprovação lê este arquivo (ADR-0021/0022). Nunca vai para o Git.",
      "CHAVE_AUTORIZACAO_PRIVADA=$($par[0])") | Set-Content ".env.portao" -Encoding utf8
    $linhas = Get-Content ".env" | Where-Object { $_ -notmatch "^CHAVE_AUTORIZACAO(_PRIVADA|_PUBLICA)?=" }
    $linhas += "CHAVE_AUTORIZACAO_PUBLICA=$($par[1])"
    $linhas | Set-Content ".env" -Encoding utf8
    Write-Host "   Par de chaves de autorização criado (privada em .env.portao, pública no .env)." -ForegroundColor Green
}
# Só o seu usuário do Windows pode ler o .env e as pastas com dados pessoais.
# Roda sempre (não só na criação), para corrigir permissões alteradas sem querer.
foreach ($arquivo in @(".env", ".env.portao")) {
    if (Test-Path $arquivo) { icacls $arquivo /inheritance:r /grant:r "$($env:USERNAME):(R,W)" | Out-Null }
}
foreach ($pasta in @("dados", "exports", "cvs")) {
    if (-not (Test-Path $pasta)) { New-Item -ItemType Directory $pasta | Out-Null }
    icacls $pasta /inheritance:r /grant:r "$($env:USERNAME):(OI)(CI)F" | Out-Null
}
Write-Host "   .env, .env.portao, dados\, exports\ e cvs\ acessíveis só pelo seu usuário." -ForegroundColor Green

Write-Host "5/5 Conferindo..." -ForegroundColor Cyan
.\.venv\Scripts\python.exe -m agente_vagas verificar
Write-Host "Pronto! Próximo: .\scripts\checar.ps1" -ForegroundColor Green
