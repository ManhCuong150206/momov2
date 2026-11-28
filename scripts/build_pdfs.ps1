# Xuất PDF từ HTML bằng Edge/Chrome headless (T074, T075).
#   powershell -File scripts/build_pdfs.ps1 [-Url https://scamshield.example.com]
# -Url: thay chỗ ĐIỀN_URL_CÔNG_KHAI_SAU_KHI_DEPLOY trong hướng dẫn trước khi xuất.
param([string]$Url = "")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$browser = @(
  "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
  "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
  "$env:ProgramFiles\Google\Chrome\Application\chrome.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $browser) { throw "Không tìm thấy Edge hoặc Chrome" }

function Export-Pdf([string]$html, [string]$pdf) {
  $src = Join-Path $root $html
  $tmp = $null
  if ($Url -and (Get-Content $src -Raw -Encoding utf8) -match "ĐIỀN_URL_CÔNG_KHAI_SAU_KHI_DEPLOY") {
    $tmp = Join-Path (Split-Path $src) ("_tmp_" + (Split-Path $src -Leaf))
    $text = (Get-Content $src -Raw -Encoding utf8).Replace("ĐIỀN_URL_CÔNG_KHAI_SAU_KHI_DEPLOY", [Security.SecurityElement]::Escape($Url))
    [IO.File]::WriteAllText($tmp, $text, (New-Object Text.UTF8Encoding $false))
    $src = $tmp
  }
  $out = Join-Path $root $pdf
  $uri = ([Uri]$src).AbsoluteUri
  $args = @("--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=5000", "--print-to-pdf=`"$out`"", "`"$uri`"")
  if (Test-Path $out) { Remove-Item $out }
  Start-Process -FilePath $browser -ArgumentList $args -Wait -WindowStyle Hidden -RedirectStandardError (Join-Path $env:TEMP "pdf_err.txt")
  Start-Sleep -Milliseconds 500
  if ($tmp) { Remove-Item $tmp }
  if (-not (Test-Path $out)) { throw "Không tạo được $pdf" }
  $bytes = [IO.File]::ReadAllBytes($out)
  $pages = ([regex]::Matches([Text.Encoding]::ASCII.GetString($bytes), "/Type\s*/Page[^s]")).Count
  "{0}: {1} trang, {2:N0} KB" -f $pdf, $pages, ($bytes.Length / 1KB)
}

Export-Pdf "docs\huong-dan.html" "docs\huong-dan.pdf"
if (Test-Path (Join-Path $root "docs\slide.html")) { Export-Pdf "docs\slide.html" "docs\slide.pdf" }
