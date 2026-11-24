# One-time setup of the chat service's AWS secrets, parameter and database. Run it yourself in
# PowerShell with your admin AWS profile (Claude's tools are not allowed to write secrets):
#
#   .\scripts\deploy\create-chat-aws-resources.ps1 -ApiPrefix '/api/v1/chat'
#
# It creates:
#   - Secrets Manager  pulse/app/CHAT_INTERNAL_API_KEY  random key shared with the Node server
#   - Secrets Manager  pulse/app/CHAT_DATABASE_URL      URL of the chat database (random password)
#   - Parameter Store  /pulse/chat/api-prefix           the route prefix (same value on the Node
#                                                       server as CHAT_SERVICE_API_PREFIX)
#   - the database pulse_chat and the role pulse_chat_app on the shared RDS instance, through SSM on
#     the app box (create-chat-database.sh)
# No secret value is printed. Safe to read before running; it stops on the first error. If a secret
# already exists the script stops there: delete or update that one by hand first.
param(
    [Parameter(Mandatory = $true)]
    [string]$ApiPrefix
)

$ErrorActionPreference = 'Stop'
$region = 'eu-central-1'
$dbHost = 'pulse-db.cpwwgeuy62ph.eu-central-1.rds.amazonaws.com'
$boxScript = Join-Path $PSScriptRoot 'create-chat-database.sh'

function New-HexSecret([int]$bytes) {
    $data = [System.Security.Cryptography.RandomNumberGenerator]::GetBytes($bytes)
    return -join ($data | ForEach-Object { $_.ToString('x2') })
}

function Invoke-Aws {
    & aws @args
    if ($LASTEXITCODE -ne 0) { throw "aws $($args[0]) $($args[1]) failed" }
}

Write-Host 'Creating the internal key secret...'
Invoke-Aws secretsmanager create-secret --region $region --name pulse/app/CHAT_INTERNAL_API_KEY `
    --description 'Shared key between the Node server and the chat service' `
    --secret-string (New-HexSecret 32) --query Name --output text

Write-Host 'Creating the database URL secret...'
$dbPassword = New-HexSecret 24
$dbUrl = "postgresql://pulse_chat_app:$dbPassword@${dbHost}:5432/pulse_chat" +
    '?sslmode=verify-full&sslrootcert=/etc/ssl/rds-global-bundle.pem'
Invoke-Aws secretsmanager create-secret --region $region --name pulse/app/CHAT_DATABASE_URL `
    --description 'Chat service database URL (own database and role on the shared RDS)' `
    --secret-string $dbUrl --query Name --output text

Write-Host 'Writing the API prefix parameter...'
Invoke-Aws ssm put-parameter --region $region --name /pulse/chat/api-prefix --type String `
    --value $ApiPrefix --overwrite

Write-Host 'Creating the database and role on RDS through the app box...'
$paramsFile = New-TemporaryFile
try {
    @{ commands = @((Get-Content -Raw $boxScript)) } | ConvertTo-Json -Compress |
        Set-Content -Path $paramsFile -Encoding ascii
    $commandId = (& aws ssm send-command --region $region --document-name AWS-RunShellScript `
        --targets 'Key=tag:Name,Values=pulse-server' --timeout-seconds 300 `
        --parameters "file://$paramsFile" --query Command.CommandId --output text)
    if ($LASTEXITCODE -ne 0) { throw 'ssm send-command failed' }
} finally {
    Remove-Item $paramsFile -ErrorAction SilentlyContinue
}

$instanceId = $null
for ($i = 0; $i -lt 12 -and -not $instanceId; $i++) {
    Start-Sleep -Seconds 5
    $found = (& aws ssm list-command-invocations --region $region --command-id $commandId `
        --query 'CommandInvocations[0].InstanceId' --output text)
    if ($found -and $found -ne 'None') { $instanceId = $found }
}
if (-not $instanceId) { throw 'No instance received the command.' }

for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Seconds 5
    $status = (& aws ssm get-command-invocation --region $region --command-id $commandId `
        --instance-id $instanceId --query Status --output text)
    Write-Host "status: $status"
    if ($status -eq 'Success') {
        Write-Host 'Done. Next: set CHAT_API_PREFIX, CHAT_INTERNAL_API_KEY on the Node side and deploy.'
        exit 0
    }
    if ($status -in 'Failed', 'Cancelled', 'TimedOut') {
        & aws ssm get-command-invocation --region $region --command-id $commandId `
            --instance-id $instanceId --query StandardErrorContent --output text
        throw "Database setup $status"
    }
}
throw 'Timed out waiting for the database setup.'
