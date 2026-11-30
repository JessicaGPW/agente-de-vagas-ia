# Agenda a rotina diária no Agendador de Tarefas do Windows (Etapa 6, ADR-0020).
#   .\scripts\agendar-rotina.ps1              # todo dia às 15h
#   .\scripts\agendar-rotina.ps1 -Hora 8:30   # outro horário
#   .\scripts\agendar-rotina.ps1 -Remover     # tira o agendamento
# Roda com o seu usuário, sem administrador. Se o PC estiver desligado às 15h, a rotina
# roda quando ele ligar (StartWhenAvailable).
param(
    [string]$Hora = "15:00",
    [switch]$Remover
)
$ErrorActionPreference = "Stop"
$nome = "agente-vagas-rotina"

if ($Remover) {
    Unregister-ScheduledTask -TaskName $nome -Confirm:$false
    Write-Host "Agendamento removido." -ForegroundColor Green
    exit 0
}

$projeto = Split-Path -Parent $PSScriptRoot
$script = Join-Path $PSScriptRoot "rodar-rotina.ps1"
$acao = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`"" -WorkingDirectory $projeto
$quando = New-ScheduledTaskTrigger -Daily -At $Hora
$opcoes = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
Register-ScheduledTask -TaskName $nome -Action $acao -Trigger $quando -Settings $opcoes `
    -Description "Agente de vagas: coleta, análise ATS e resumo no Telegram" -Force | Out-Null
Write-Host "Rotina agendada todo dia às $Hora (tarefa '$nome')." -ForegroundColor Green
Write-Host "Para testar agora: Start-ScheduledTask -TaskName $nome"
