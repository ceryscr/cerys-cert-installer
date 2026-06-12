# Constroi o Cerys Cert Installer v2 como pacote Windows distribuivel.
# Pre-requisitos:
#   - Python 3.10+ no PATH
#   - PowerShell 5+
#
# Saida:
#   dist/Cerys-CertInstaller/ (folder app)
#   dist/Cerys-CertInstaller.zip
#
# Opcional: NSIS para gerar installer .exe (instrucoes no README).

$ErrorActionPreference = "Stop"
Set-Location -Path (Split-Path -Parent $PSScriptRoot)

Write-Host "[*] Instalando dependencias..." -ForegroundColor Cyan
python -m pip install --upgrade pip
python -m pip install --upgrade pyinstaller "PySide6>=6.6"

Write-Host "[*] Construindo executavel com PyInstaller..." -ForegroundColor Cyan
python -m PyInstaller packaging/build-windows.spec --clean --noconfirm

Write-Host "[*] Gerando zip da distribuicao..." -ForegroundColor Cyan
$DistDir = "dist/Cerys-CertInstaller"
$ZipPath = "dist/Cerys-CertInstaller.zip"
if (Test-Path $ZipPath) {
    Remove-Item $ZipPath
}
Compress-Archive -Path "$DistDir/*" -DestinationPath $ZipPath -CompressionLevel Optimal

Write-Host ""
Write-Host "[OK] Build concluido." -ForegroundColor Green
Write-Host "  Pasta:   $DistDir"
Write-Host "  Arquivo: $ZipPath"
$Size = (Get-Item $ZipPath).Length / 1MB
Write-Host ("  Tamanho: {0:N1} MB" -f $Size)
