$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$doc = Join-Path $root '交付材料\课程论文_人源与小鼠TCR序列特征的差异及其稳定性_重修版.docx'
$pdf = Join-Path $root '交付材料\课程论文_人源与小鼠TCR序列特征的差异及其稳定性_重修版.pdf'
$word = New-Object -ComObject Word.Application
try {
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $document = $word.Documents.Open((Resolve-Path $doc).Path, $false, $true)
    $document.ExportAsFixedFormat((Resolve-Path (Split-Path $pdf)).Path + '\' + (Split-Path $pdf -Leaf), 17, $false, 0, 0, 1, 999999, 0, $true, $true, 0, $true, $true, $false)
    $document.Close($false)
    Write-Host "PDF written to $pdf"
}
finally {
    if ($word) { $word.Quit() }
}
