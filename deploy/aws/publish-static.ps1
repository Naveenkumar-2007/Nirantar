param([Parameter(Mandatory)][string]$AppId,[Parameter(Mandatory)][string]$Build)
$ErrorActionPreference = 'Stop'
$cli = Join-Path $env:LOCALAPPDATA 'Programs\Amazon\AWSCLIV2\aws.exe'
$opts = @('--profile','nirantar-pilot','--region','ap-south-1','--no-cli-pager','--output','json')
$name = & $cli @opts amplify get-app --app-id $AppId --query 'app.name' | ConvertFrom-Json
if ($name -ne 'nirantar-v1-public') { throw 'Unexpected Amplify destination' }
$site = (Resolve-Path -LiteralPath (Join-Path $Build 'bundle/site')).Path
foreach ($page in 'index.html','welcome/index.html','welcome/demo/index.html','welcome/access/index.html') {
    if (!(Test-Path (Join-Path $site $page))) { throw "Missing $page" }
}
foreach ($entry in Get-ChildItem -Recurse -Force -LiteralPath $site) {
    if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unexpected link' }
    if (!$entry.PSIsContainer -and $entry.Extension -notin '.js','.css','.html','.txt','.webp','.woff2') {
        throw "Unexpected asset $($entry.Name)"
    }
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = Join-Path (Resolve-Path $Build).Path ("site-"+[guid]::NewGuid()+".zip")
$archive = [IO.Compression.ZipFile]::Open($zip,'Create')
try {
    foreach ($file in Get-ChildItem -Recurse -Force -File -LiteralPath $site) {
        $key = $file.FullName.Substring($site.Length+1).Replace('\','/')
        $null = [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive,$file.FullName,$key)
    }
} finally { $archive.Dispose() }
$target = @('amplify','create-deployment','--app-id',$AppId,'--branch-name','main')
$job = & $cli @opts @target | ConvertFrom-Json
if (!$job.jobId -or ([uri]$job.zipUploadUrl).Scheme -ne 'https' -or ([uri]$job.zipUploadUrl).Host -notlike '*.amazonaws.com') { throw 'Missing trusted AWS upload destination' }
try {
    $ProgressPreference = 'SilentlyContinue'
    $null = Invoke-WebRequest -UseBasicParsing -Method Put -Uri $job.zipUploadUrl -InFile $zip -ContentType 'application/zip'
} catch { throw 'Upload failed. Presigned URL redacted.' }
& $cli @opts amplify start-deployment --app-id $AppId --branch-name main --job-id $job.jobId --query 'jobSummary.[jobId,status]'
if ($LASTEXITCODE) { throw 'Deployment did not start' }
