# build_release.ps1 — 一键重新打包
#   1) 主程序 dist exe          -> .\HandwriteStudio.exe
#   2) 安装包（含素材）          -> .\HandwriteStudio_Setup.exe
# 用法：  .\build_release.ps1
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

Write-Host "[1/5] 清理旧产物…" -ForegroundColor Cyan
Remove-Item dist, build, *.spec, payload -Recurse -Force -ErrorAction SilentlyContinue

Write-Host "[2/5] 打包主程序…" -ForegroundColor Cyan
python -m PyInstaller --noconfirm --onefile --windowed --name HandwriteStudio `
    --icon app_icon.ico `
    --hidden-import fontTools.ttLib --hidden-import numpy `
    --hidden-import PIL._tkinter_finder --hidden-import tkinter.ttk `
    --hidden-import asset_paths handwrite_gui.py | Out-Null
Move-Item dist\HandwriteStudio.exe .\HandwriteStudio.exe -Force

Write-Host "[3/5] 准备安装包内容…" -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path payload | Out-Null
Copy-Item HandwriteStudio.exe payload\ -Force
Copy-Item assets payload\assets -Recurse -Force

Write-Host "[4/5] 打包安装程序…" -ForegroundColor Cyan
python -m PyInstaller --noconfirm --onefile --windowed --name HandwriteStudio_Setup `
    --icon app_icon.ico --add-data "payload;payload" installer.py | Out-Null
Move-Item dist\HandwriteStudio_Setup.exe .\HandwriteStudio_Setup.exe -Force

Write-Host "[5/5] 清理中间文件…" -ForegroundColor Cyan
Remove-Item dist, build, *.spec, payload -Recurse -Force -ErrorAction SilentlyContinue

$app = Get-Item .\HandwriteStudio.exe
$setup = Get-Item .\HandwriteStudio_Setup.exe
Write-Host ""
Write-Host "完成：" -ForegroundColor Green
Write-Host ("  主程序  {0}  ({1:N1} MB)" -f $app.Name, ($app.Length / 1MB))
Write-Host ("  安装包  {0}  ({1:N1} MB)" -f $setup.Name, ($setup.Length / 1MB))
