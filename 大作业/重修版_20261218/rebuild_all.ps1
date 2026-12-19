$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = 'D:/Python/python.exe'
$env:PYTHONPATH = 'E:/健康实践/lesson_12/.deps'
Push-Location $root
try {
    & $python run.py --source 'data/full_training_set_146pmhc.csv'
    & $python figures.py
    & $python tools/verify_results.py
    & $python build_paper.py
    & "$root/export_pdf.ps1"
} finally { Pop-Location }
