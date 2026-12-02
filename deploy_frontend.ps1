# Rebuilds and redeploys only the frontend (Static Web Apps), against the backend's current address and
# shared key. Use this after a frontend-only change, so the backend (and its API_KEY) are left untouched.
# Run from the repo root in PowerShell after `az login`. Reads the key from Azure, never prints it.
$ErrorActionPreference = "Continue"

$rg  = "insu_rag_rg"
$api = "insur-rag-api"
$web = "insur-rag-web"

function Run($cmd) { Invoke-Expression $cmd; if ($LASTEXITCODE -ne 0) { throw "Failed: $cmd" } }

$apiHost = az containerapp show --name $api --resource-group $rg --query properties.configuration.ingress.fqdn -o tsv
$apiKey = az containerapp secret show --name $api --resource-group $rg --secret-name api-key --query value -o tsv
if (-not $apiKey) { throw "Could not read the api-key secret from container app $api" }

Push-Location frontend
$env:VITE_API_URL = "https://$apiHost"
$env:VITE_API_KEY = $apiKey
Run "npm install"
Run "npm run build"
$token = az staticwebapp secrets list --name $web --resource-group $rg --query properties.apiKey -o tsv
Run "npx --yes @azure/static-web-apps-cli deploy ./dist --deployment-token $token --env production"
Pop-Location

Write-Host "Frontend redeployed: https://$(az staticwebapp show --name $web --resource-group $rg --query defaultHostname -o tsv)"
