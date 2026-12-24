$ErrorActionPreference="Stop"
Set-Location -LiteralPath "D:\Saphire"
$Python=".\.venv\Scripts\python.exe"
if(-not(Test-Path $Python)){$Python="python"}
& $Python ".\Saphire.py"
