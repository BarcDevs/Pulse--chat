# Generates a random CHAT_INTERNAL_API_KEY and puts it on the clipboard. It is never printed.
# Paste it into .env.local here and into the same variable on the Node server.
$bytes = [System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32)
$key = [Convert]::ToBase64String($bytes)
Set-Clipboard -Value $key
Write-Host 'CHAT_INTERNAL_API_KEY is on the clipboard (not printed). Paste it now.'
