# 把本地仓库推到 GitHub（首次会弹浏览器登录，登录一次即可）
# 用法：右键“使用 PowerShell 运行”，或在终端里：
#   powershell -ExecutionPolicy Bypass -File .\推送.ps1 -RepoUrl https://github.com/你的用户名/exam-review-pack-mcp.git
param(
    [string]$RepoUrl = "https://github.com/sheqianhao/exam-review-pack-mcp.git"
)
$ErrorActionPreference = 'Stop'
$git = "C:\Program Files\Git\cmd\git.exe"
if (-not (Test-Path $git)) { $git = "git" }

Set-Location $PSScriptRoot

if (-not $RepoUrl) {
    Write-Host "先到 https://github.com/new 建一个空仓库（不要勾 README / .gitignore / license）" -ForegroundColor Cyan
    Write-Host "仓库名必须是：exam-review-pack-mcp（已预填，直接回车）"
    $RepoUrl = Read-Host "把仓库地址粘进来（形如 https://github.com/you/exam-review-pack-mcp.git）"
}
if ($RepoUrl -notmatch '^https://github\.com/.+/.+\.git$') {
    Write-Host "地址格式不对，应以 https://github.com/用户名/仓库名.git 结尾" -ForegroundColor Red
    exit 1
}

Write-Host "`n[1/3] 检查工作区..." -ForegroundColor Cyan
& $git status --short
if ((& $git status --porcelain)) { Write-Host "有未提交改动，先提交再推送" -ForegroundColor Yellow; exit 1 }

Write-Host "`n[2/3] 设置 remote..." -ForegroundColor Cyan
& $git remote remove origin 2>$null | Out-Null
& $git remote add origin $RepoUrl
& $git remote -v

Write-Host "`n[3/3] 推送 main 与 tag（首次会弹出 GitHub 登录窗口）..." -ForegroundColor Cyan
& $git push -u origin main
& $git push --tags

Write-Host "`n完成。仓库：$RepoUrl" -ForegroundColor Green
Write-Host "以后更新：改代码 -> git add -A; git commit -m '说明'; git push" -ForegroundColor Green
