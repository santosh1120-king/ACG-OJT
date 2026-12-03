# Save your Groq API key into backend\.env. YOU run this; the key is typed hidden and stays on this PC.
$ErrorActionPreference = 'Stop'
$envFile = Join-Path $PSScriptRoot '..\backend\.env'

$secure = Read-Host 'Paste your Groq API key' -AsSecureString
$key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)).Trim()
if (-not $key.StartsWith('gsk_')) { Write-Host 'Groq keys start with gsk_. Nothing was changed.'; exit 1 }

$lines = @(Get-Content $envFile -Encoding UTF8 | Where-Object { $_ -notmatch '^GROQ_(API_KEY|MODEL)=' })
$lines += "GROQ_API_KEY=$key"
$lines += 'GROQ_MODEL=openai/gpt-oss-120b'
[IO.File]::WriteAllLines((Resolve-Path $envFile), [string[]]$lines)

Write-Host 'Saved GROQ_API_KEY to backend\.env. Restart the backend (Ctrl+C in its terminal, then start it again).'
