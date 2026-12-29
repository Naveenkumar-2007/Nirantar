# Run in two terminals, once with -Port 13010 and once with -Port 18081.
param([Parameter(Mandatory)][ValidateSet(13010,18081)][int]$Port)
$ErrorActionPreference = 'Stop'
$env:Path += ";$env:ProgramFiles\Amazon\SessionManagerPlugin\bin"
$cli = Join-Path $env:LOCALAPPDATA 'Programs\Amazon\AWSCLIV2\aws.exe'
if (!(Test-Path $cli)) { $cli = (Get-Command aws.exe).Source }
$null = Get-Command session-manager-plugin.exe
$opts = @('--profile','nirantar-pilot','--region','ap-south-1','--no-cli-pager')
$instance = & $cli @opts cloudformation describe-stack-resource --stack-name nirantar-v1-pilot --logical-resource-id Host --query StackResourceDetail.PhysicalResourceId --output text
if ($LASTEXITCODE -or $instance -notmatch '^i-[0-9a-f]+$') { throw 'Cannot find pilot. Check sign-in.' }
Write-Output 'Keep this terminal open. Ctrl+C disconnects but does not stop EC2.'
& $cli @opts ssm start-session --target $instance --document-name AWS-StartPortForwardingSession --parameters "portNumber=$Port,localPortNumber=$Port"
if ($LASTEXITCODE) { throw 'Connection failed. Check host status and AWS session.' }
