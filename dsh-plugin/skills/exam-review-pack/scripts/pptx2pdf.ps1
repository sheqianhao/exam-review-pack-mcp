# 用 PowerPoint COM 把 PPTX 导出成 PDF（1 张幻灯片 = 1 页）
# 用法：powershell -NoProfile -ExecutionPolicy Bypass -File pptx2pdf.ps1 -In <pptx> -Out <pdf>
param(
    [Parameter(Mandatory = $true)][string]$In,
    [Parameter(Mandatory = $true)][string]$Out
)
$ErrorActionPreference = 'Stop'
$app = $null
$pres = $null
try {
    $app = New-Object -ComObject PowerPoint.Application
    $pres = $app.Presentations.Open($In, $true, $false, $false)   # ReadOnly, Untitled, WithWindow=false
    $pres.SaveAs($Out, 32)                                        # 32 = ppSaveAsPDF
    Write-Output "OK $Out"
}
catch {
    Write-Error $_.Exception.Message
    exit 1
}
finally {
    if ($pres) { try { $pres.Close() } catch {} }
    if ($app) { try { $app.Quit() } catch {} }
}
