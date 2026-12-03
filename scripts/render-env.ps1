# Prepare the three secret variables for the Render backend. YOU run this; it contains no secrets.
# It asks for your Supabase secret key (hidden), saves it to backend\.env, reads your Gemini key from
# that file, generates a new JWT secret, and puts all three on the clipboard for Render's "Add from .env".

$ErrorActionPreference = 'Stop'
$envFile = Join-Path $PSScriptRoot '..\backend\.env'
$lines = Get-Content $envFile -Encoding UTF8

$secure = Read-Host 'Paste your Supabase secret / service_role key' -AsSecureString
$key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)).Trim()

$ok = $key.StartsWith('sb_secret_')
if (-not $ok -and $key.StartsWith('eyJ')) {
    $payload = $key.Split('.')[1].Replace('-', '+').Replace('_', '/')
    while ($payload.Length % 4) { $payload += '=' }
    $ok = ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($payload)) | ConvertFrom-Json).role -eq 'service_role'
}
if (-not $ok) { Write-Host 'That is not a secret / service_role key (did you copy the anon or publishable key?). Nothing was changed.'; exit 1 }

$gemini = ($lines | Where-Object { $_ -match '^GEMINI_API_KEY=' } | Select-Object -First 1) -replace '^GEMINI_API_KEY=', ''
if (-not $gemini) { Write-Host 'GEMINI_API_KEY is missing from backend\.env. Nothing was changed.'; exit 1 }

$bytes = New-Object byte[] 48
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$jwt = [Convert]::ToBase64String($bytes).Replace('+', '-').Replace('/', '_')

# Keep local development working: store the same Supabase key in backend\.env (written without a BOM).
$updated = $lines | ForEach-Object { if ($_ -match '^SUPABASE_KEY=') { "SUPABASE_KEY=$key" } else { $_ } }
[IO.File]::WriteAllLines((Resolve-Path $envFile), [string[]]$updated)

Set-Clipboard -Value "SUPABASE_KEY=$key`nJWT_SECRET_KEY=$jwt`nGEMINI_API_KEY=$gemini"

Write-Host ''
Write-Host 'Copied 3 variables to the clipboard and updated SUPABASE_KEY in backend\.env.'
Write-Host 'Now: Render > acg-ojt-api > Environment > Add from .env > paste > Save, rebuild and deploy.'
Write-Host 'Afterwards, copy any other text so the keys do not stay on your clipboard.'
Start-Process 'https://dashboard.render.com/web/srv-dc88u2om7kps73dgaii0/env'
