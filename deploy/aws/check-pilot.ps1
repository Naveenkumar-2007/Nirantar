# Reads account and region state. Does not launch or mutate AWS resources.
$ErrorActionPreference = 'Stop'
$aws = Join-Path $env:LOCALAPPDATA 'Programs\Amazon\AWSCLIV2\aws.exe'
if (!(Test-Path $aws)) { $aws = (Get-Command aws.exe).Source }
function Read-PilotAws {
    param([string]$Region, [string[]]$Arguments)
    $result = & $aws --profile nirantar-pilot --region $Region --output json --no-cli-pager @Arguments
    if ($LASTEXITCODE) { throw 'AWS preflight failed. No infrastructure requested.' }
    return ($result | ConvertFrom-Json)
}
$region = 'ap-south-1'
$identity = Read-PilotAws $region @('sts','get-caller-identity')
if (!$identity.Account -or $identity.Arn -match ':root$') { throw 'Use a non-root project identity.' }
$plan = Read-PilotAws 'us-east-1' @('freetier','get-account-plan-state')
if ($plan.accountId -ne $identity.Account -or $plan.accountPlanType -ne 'FREE' -or $plan.accountPlanStatus -ne 'ACTIVE') { throw 'Active Free Plan not confirmed.' }
$credits = $plan.accountPlanRemainingCredits
if ($credits.unit -ne 'USD' -or $credits.amount -le 0) { throw 'No verified USD credit balance.' }
Write-Output "Free plan balance USD $($credits.amount), expires $($plan.accountPlanExpirationDate)"
$info = (Read-PilotAws $region @('ec2','describe-instance-types','--instance-types','m7i-flex.large')).InstanceTypes[0]
if (!$info.FreeTierEligible -or $info.MemoryInfo.SizeInMiB -lt 8192) { throw 'Pilot type unavailable or ineligible.' }
$zones = (Read-PilotAws $region @('ec2','describe-instance-type-offerings','--location-type','availability-zone','--filters','Name=instance-type,Values=m7i-flex.large')).InstanceTypeOfferings.Location
$subnets = (Read-PilotAws $region @('ec2','describe-subnets','--filters','Name=default-for-az,Values=true')).Subnets
$eligible = @($subnets | Where-Object { $_.AvailabilityZone -in $zones -and $_.AvailableIpAddressCount -gt 0 })
if (!$eligible.Count) { throw 'No eligible default subnet. Review networking.' }
$template = Join-Path $PSScriptRoot 'private-pilot.yaml'
$null = Read-PilotAws $region @('cloudformation','validate-template','--template-body',"file://$template")
Write-Output "AWS validated template. Candidate subnets: $($eligible.Count). Review routes, quotas and cost before launch."
