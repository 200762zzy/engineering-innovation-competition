# 推送前自检：拦住「大文件 / 改了只读目录 / 坏链接 / 网盘恢复的旧文件」
# 用法：powershell -NoProfile -File tools/check_staged.ps1
# 退出码：0 = 通过（可能有警告）；1 = 有必须处理的问题

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

$fail = 0
$warn = 0

function Say-Fail($m) { Write-Host "[必须处理] $m" -ForegroundColor Red; $script:fail++ }
function Say-Warn($m) { Write-Host "[提醒]     $m" -ForegroundColor Yellow; $script:warn++ }
function Say-Ok($m)   { Write-Host "[通过]     $m" -ForegroundColor Green }

# ── 取暂存区 ────────────────────────────────────────────
$status = @(git diff --cached --name-status --diff-filter=ACMRD)
if ($status.Count -eq 0) {
    Write-Host "暂存区是空的，没有要检查的内容。"
    exit 0
}

$files = @()
foreach ($line in $status) {
    if ([string]::IsNullOrWhiteSpace($line)) { continue }
    $parts = $line -split "`t"
    $files += [pscustomobject]@{ Status = $parts[0]; Path = $parts[1] }
}

Write-Host ("检查 {0} 个暂存文件…" -f $files.Count)
Write-Host ""

# ── 1. 大文件 ───────────────────────────────────────────
foreach ($f in $files) {
    if ($f.Status -eq 'D') { continue }
    $full = Join-Path $root $f.Path
    if (-not (Test-Path $full)) { continue }
    $mb = (Get-Item $full).Length / 1MB
    if ($mb -gt 100) {
        Say-Fail ("{0} 有 {1:N1} MB，超过 GitHub 100 MB 硬限制，推不上去" -f $f.Path, $mb)
    } elseif ($mb -gt 10) {
        Say-Warn ("{0} 有 {1:N1} MB，大文件请确认是否该入库（STEP 放网盘）" -f $f.Path, $mb)
    }
}

# ── 2. 只读目录 ─────────────────────────────────────────
$protected = @('assets/rules/', 'assets/guides/', 'assets/figures/')
foreach ($f in $files) {
    foreach ($p in $protected) {
        if ($f.Path -like "$p*") {
            if ($f.Status -eq 'A') { Say-Ok ("新增官方文件：{0}（记得登记 assets/SOURCES.md）" -f $f.Path) }
            else { Say-Fail ("{0} 被{1}，官方原件只增不改" -f $f.Path,
                $(if ($f.Status -eq 'D') { '删除' } else { '修改' })) }
        }
    }
    if ($f.Path -like 'news/*' -or $f.Path -like 'state/*') {
        Say-Warn ("{0} 由脚本/Actions 维护，确认不是手改（手改会破坏去重基线）" -f $f.Path)
    }
    if ($f.Path -like '*/原件/*') {
        Say-Warn ("{0} 属于第三方原件，内容应保持原样" -f $f.Path)
    }
}

# ── 3. 文档链接 ─────────────────────────────────────────
$md = @($files | Where-Object { $_.Path -like '*.md' -and $_.Status -ne 'D' })
$linkChecked = 0
foreach ($f in $md) {
    $full = Join-Path $root $f.Path
    if (-not (Test-Path $full)) { continue }
    $dir = Split-Path $full -Parent
    $text = Get-Content $full -Raw -Encoding UTF8
    foreach ($m in [regex]::Matches($text, '\]\((?<u>[^)#\s]+)(#[^)]*)?\)')) {
        $u = $m.Groups['u'].Value
        if ($u -match '^(https?:|mailto:)') { continue }
        $linkChecked++
        $decoded = [uri]::UnescapeDataString($u.Trim('<', '>'))
        $target = if ($decoded.StartsWith('/')) { Join-Path $root $decoded.TrimStart('/') } else { Join-Path $dir $decoded }
    # %20 等 URL 编码要先解码，否则会把合法链接误判为失效
    $decoded = [System.Uri]::UnescapeDataString($target)
    if (-not (Test-Path $decoded)) { Say-Fail ("{0} 里的链接失效：{1}" -f $f.Path, $u) }
    }
}
Say-Ok ("文档链接检查完成，共 {0} 条" -f $linkChecked)

# ── 4. 提交信息 ─────────────────────────────────────────
$lastMsg = (git log -1 --pretty=%s 2>$null)
if ($lastMsg) {
    if ($lastMsg -match '^(docs|feat|fix|ref|research|chore|cad|vision)(\(.+\))?:\s*\S') { Say-Ok "上一条提交信息格式正确" }
    else { Say-Warn ("上一条提交信息不符合「类型: 说明」格式：{0}" -f $lastMsg) }
}

# ── 5. 未跟踪的大文件 ───────────────────────────────────
$untracked = @(git ls-files --others --exclude-standard)
foreach ($u in $untracked) {
    $full = Join-Path $root $u
    if (Test-Path $full -PathType Leaf) {
        $mb = (Get-Item $full).Length / 1MB
        if ($mb -gt 50) { Say-Warn ("未跟踪的大文件（记得别 add）：{0}（{1:N0} MB）" -f $u, $mb) }
    }
}

# ── 结果 ────────────────────────────────────────────────
Write-Host ""
if ($fail -gt 0) {
    Write-Host ("有 {0} 项必须处理，{1} 项提醒。" -f $fail, $warn) -ForegroundColor Red
    exit 1
}
Write-Host ("全部通过（{0} 项提醒）。" -f $warn) -ForegroundColor Green
exit 0