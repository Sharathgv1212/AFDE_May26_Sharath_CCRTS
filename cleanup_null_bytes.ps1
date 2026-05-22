# cleanup_null_bytes.ps1
# -----------------------
# Strip trailing null-byte padding from every text file in the repo.
# Run this ONCE if you downloaded the project from Cowork and Python
# complains about "source code string cannot contain null bytes" or
# you see weird trailing whitespace in source files.
#
# Usage (from the repo root):
#     .\cleanup_null_bytes.ps1

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$extensions = @(
    "*.py","*.md","*.json","*.txt","*.sql","*.jsx","*.js",
    "*.css","*.html","*.ps1",".gitignore",".env.example"
)

$total = 0
$fixed = 0
foreach ($ext in $extensions) {
    Get-ChildItem -Path $root -Recurse -Filter $ext -File `
        -Exclude "node_modules","__pycache__",".venv","venv" `
        | Where-Object { $_.FullName -notmatch '\\(node_modules|__pycache__|\.venv|venv|dist|\.vite)\\' } `
        | ForEach-Object {
        $total++
        $path = $_.FullName
        $bytes = [System.IO.File]::ReadAllBytes($path)
        $nulls = ($bytes | Where-Object { $_ -eq 0 } | Measure-Object).Count
        if ($nulls -gt 0) {
            $clean = $bytes | Where-Object { $_ -ne 0 }
            [System.IO.File]::WriteAllBytes($path, [byte[]]$clean)
            $fixed++
            Write-Host ("  cleaned ({0} nulls): {1}" -f $nulls, $path.Substring($root.Length + 1))
        }
    }
}
Write-Host ""
Write-Host ("Done. Scanned {0} files, cleaned {1}." -f $total, $fixed) -ForegroundColor Green
