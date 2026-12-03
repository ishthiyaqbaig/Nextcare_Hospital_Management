# Safe read-only environment verification for NextCare (Windows PowerShell 5.1)
Write-Host "=== Toolchain Versions ==="
git --version
py -3.11 --version
node --version
npm --version
docker --version
docker compose version

Write-Host "`n=== Local Services ==="
docker ps --filter "name=nextcare-redis" --format "table {{.Names}}`t{{.Image}}`t{{.Status}}`t{{.Ports}}"
docker exec nextcare-redis redis-cli ping
Get-Service -Name "*postgres*" | Select-Object Name, Status, DisplayName
Write-Host "Port 5432 open:" (Test-NetConnection -ComputerName 127.0.0.1 -Port 5432 -InformationLevel Quiet)
Write-Host "Port 6379 open:" (Test-NetConnection -ComputerName 127.0.0.1 -Port 6379 -InformationLevel Quiet)

Write-Host "`n=== Repository Validation ==="
py -3.11 scripts/validate_repo.py
