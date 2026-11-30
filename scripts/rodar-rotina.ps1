# Roda a rotina diária (Etapa 6, ADR-0020). Chamado pelo Agendador de Tarefas do Windows
# (veja agendar-rotina.ps1), mas também pode ser rodado à mão:
#   .\scripts\rodar-rotina.ps1
# A saída vai para dados\logs\rotina-AAAA-MM.log (pasta protegida, fora do Git).
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
$py = ".\.venv\Scripts\python.exe"
$pastaLogs = "dados\logs"
New-Item -ItemType Directory -Force -Path $pastaLogs | Out-Null
$registro = Join-Path $pastaLogs ("rotina-{0:yyyy-MM}.log" -f (Get-Date))

# O banco roda no Docker: liga o container se o Docker Desktop estiver aberto.
if (Get-Command docker -ErrorAction SilentlyContinue) {
    docker compose up -d banco *>> $registro
    Start-Sleep -Seconds 5
}

"==== $(Get-Date -Format 'yyyy-MM-dd HH:mm') ====" | Out-File -Append -Encoding utf8 $registro
$env:PYTHONIOENCODING = "utf-8"
& $py -m agente_vagas rotina *>> $registro
exit $LASTEXITCODE
