<#
  Telefonun FişOku'ya bağlanabilmesi için Windows izinlerini ayarlar.
  telefon-izni.bat          izni verir
  telefon-izni.bat -Geri    izni kaldırır, ağı yeniden "Ortak" yapar
  telefon-izni.bat -Deneme  hiçbir şeyi değiştirmeden ne yapacağını gösterir
#>
param([switch]$Geri, [switch]$Deneme, [switch]$Onaylandi)
$ErrorActionPreference = 'Stop'
$KuralAdi = 'FisOku (telefon)'
$Kok = Split-Path -Parent $PSScriptRoot

$ag = Get-NetConnectionProfile | Where-Object { $_.IPv4Connectivity -eq 'Internet' } | Select-Object -First 1
if (-not $ag) { Write-Host "`n  Bağlı bir ağ bulunamadı. Önce Wi-Fi'a bağlan.`n"; exit 1 }

if (-not $Onaylandi) {
    Write-Host ''
    if ($Geri) {
        Write-Host "  '$($ag.Name)' ağı yeniden Ortak yapılacak ve FişOku izni kaldırılacak."
    } else {
        Write-Host '  Şu iki ayar değişecek:'
        Write-Host "   1. '$($ag.Name)' ağı Özel (ev ağı) olarak işaretlenecek."
        Write-Host '      Windows bu ağdaki cihazlara daha çok güvenir, paylaşım açıksa onlar da görebilir.'
        Write-Host '   2. Yalnızca bu ağdaki cihazlar FişOku''ya (8000-8019 portları) bağlanabilecek.'
        Write-Host ''
        Write-Host '  Bunu yalnızca KENDİ EV AĞINDA yap. Kafe, okul, yurt ya da iş ağında yapma.'
        Write-Host '  Geri almak için: telefon-izni.bat -Geri'
    }
    Write-Host ''
    if (-not $Deneme) {
        if ((Read-Host '  Devam edilsin mi? (E/H)') -notmatch '^[eEyY]') { Write-Host '  Hiçbir şey değiştirilmedi.'; exit 0 }
        $yonetici = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole('Administrators')
        if (-not $yonetici) {
            Write-Host '  Windows şimdi yönetici onayı isteyecek.'
            $arg = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Onaylandi" + $(if ($Geri) { ' -Geri' })
            try { $p = Start-Process powershell.exe -Verb RunAs -ArgumentList $arg -Wait -PassThru }
            catch { Write-Host '  Yönetici onayı verilmedi, hiçbir şey değiştirilmedi.'; exit 1 }
            if ($p.ExitCode -eq 0) { Write-Host "`n  Tamam.$(if (-not $Geri) { ' FişOku açıkken telefondaki sayfayı yenile.' })`n" }
            else { Write-Host "`n  Ayar değiştirilemedi.`n" }
            exit $p.ExitCode
        }
    }
}

if ($Deneme) { $WhatIfPreference = $true }
try {
    Get-NetFirewallRule -DisplayName $KuralAdi -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    if ($Geri) {
        Set-NetConnectionProfile -InterfaceIndex $ag.InterfaceIndex -NetworkCategory Public
    } else {
        $python = & "$Kok\.venv\Scripts\python.exe" -c 'import sys; print(sys._base_executable)'
        if (-not $python) { throw 'Önce baslat.bat ile uygulamayı bir kez aç.' }
        Set-NetConnectionProfile -InterfaceIndex $ag.InterfaceIndex -NetworkCategory Private
        New-NetFirewallRule -DisplayName $KuralAdi -Direction Inbound -Action Allow -Profile Private -Protocol TCP `
            -LocalPort '8000-8019' -RemoteAddress LocalSubnet -Program $python | Out-Null
    }
} catch {
    Write-Host "`n  Hata: $($_.Exception.Message)`n"
    if ($Onaylandi) { Start-Sleep -Seconds 8 }
    exit 1
}
exit 0
