param([Parameter(Mandatory=$true)][string]$DocumentPath)
$ErrorActionPreference = 'Stop'
$reportRoot = Split-Path -Parent $DocumentPath
$checkPath = Join-Path $reportRoot 'report\word-layout-check.json'
$app = $null
$document = $null
try {
    $app = New-Object -ComObject Word.Application
    $app.Visible = $false
    $app.DisplayAlerts = 0
    $document = $app.Documents.Open($DocumentPath, $false, $true)
    $document.Repaginate()
    $headings = @()
    foreach ($paragraph in $document.Paragraphs) {
        if ($paragraph.OutlineLevel -le 2) {
            $heading = $paragraph.Range.Text.Trim()
            if ($heading.Length -gt 0) {
                $page = $paragraph.Range.Information(3)
                $headings += [PSCustomObject]@{text=$heading;page=$page}
                Write-Output "Page $page : $heading"
            }
        }
    }
    $last = $document.Range($document.Content.End - 1, $document.Content.End - 1)
    $pages = $last.Information(3)
    [PSCustomObject]@{pages=$pages;headings=$headings} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $checkPath -Encoding UTF8
    Write-Output "Total pages: $pages"
}
finally {
    if ($null -ne $document) { $document.Close(0) }
    if ($null -ne $app) { $app.Quit() }
}
