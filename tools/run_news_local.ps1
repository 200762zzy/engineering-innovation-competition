# 本机计划任务版：抓取 + 提交 + 推送
# 用法：在「任务计划程序」里新建任务，操作 = 运行此脚本
#      程序：powershell.exe
#      参数：-NoProfile -ExecutionPolicy Bypass -File "F:\Engineering Innovation Competition\tools\run_news_local.ps1"

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { $py = (Get-Command py -ErrorAction SilentlyContinue).Source }
if (-not $py) {
    Write-Host "未找到 python，请安装 Python 3 或改用 GitHub Actions 方案。"
    exit 1
}

Write-Host "[1/3] 抓取..."
& $py "tools\news_watch.py"
$code = $LASTEXITCODE

if ($code -ne 10) {
    Write-Host "本次没有新增条目（退出码 $code），结束。"
    exit 0
}

Write-Host "[2/3] 提交..."
git add news state
git commit -m "chore(news): 自动归档 $(Get-Date -Format 'yyyy-MM-dd')"

Write-Host "[3/3] 推送..."
git push

Write-Host "完成。"