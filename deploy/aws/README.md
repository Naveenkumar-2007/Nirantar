# Private AWS pilot

## Public site

The [AWS public site](https://main.d1hyn0ahcaiwje.amplifyapp.com/) serves a static Next.js export. Its simulated Recovery Lab never connects to the private database. Never upload the repository or the entire bundle to Amplify. To package a fresh release from the repository root, use a new output directory for each build.

```powershell
$build = ".local/aws-site-$(Get-Date -Format yyyyMMdd-HHmmss)"
$env:PYTHONUTF8 = '1'
python deploy/showcase/prepare.py $build --aws-static
if ($LASTEXITCODE) { throw 'Preparation failed' }
Push-Location "$build/export"
try {
    npm.cmd ci --ignore-scripts
    if ($LASTEXITCODE) { throw 'Install failed' }
    npm.cmd run build
    if ($LASTEXITCODE) { throw 'Export failed' }
} finally { Pop-Location }
python deploy/showcase/prepare.py $build --finish
if ($LASTEXITCODE) { throw 'Assembly failed' }
gitleaks dir "$build/bundle/site" --redact
if ($LASTEXITCODE) { throw 'Scan failed' }
.\deploy\aws\publish-static.ps1 -AppId d1hyn0ahcaiwje -Build $build
```

Check the Amplify job status and test nested paths, including /welcome/demo/, after each upload.

## Private services

The pilot uses synthetic records only. It runs Next.js, a restricted FastAPI process, Keycloak, PostgreSQL, Redis and local backups on one EC2 instance. The demo runs in the browser. The API permits authenticated onboarding and reads. Provider mutations, operational workers, external messaging and platform administration are disabled. Do not enter customer information or provider keys.

## Connect from Windows

Sign in with sign-in.cmd if your temporary session expired. Verify the intended project and run check-pilot.ps1 from PowerShell before starting a stopped instance. Use the Mumbai EC2 console to start the instance tagged nirantar-v1-pilot. Wait until Systems Manager reports it online. With the AWS Session Manager plugin installed, open two PowerShell terminals in the repository and keep them open.

```powershell
.\deploy\aws\connect.ps1 -Port 13010
```

```powershell
.\deploy\aws\connect.ps1 -Port 18081
```

Visit http://localhost:13010/welcome and http://localhost:13010/login on this computer. The localhost addresses forward to the AWS host. Keycloak redirects only to http://localhost:13010/auth/callback. Use a fictional identity. Email verification and password delivery are unavailable. The local development app uses different ports.

## Lifecycle

Closing a tunnel does not stop the host. Stop EC2 from the console when finished. The systemd timer pilot-stop.timer requests shutdown four hours after each boot. Check EC2 state manually. Stopped storage continues consuming credits. Never terminate the host or delete the stack without exporting required data. The encrypted root disk, database, protected service configuration and on-host backups are deleted at termination.

## Building on the host

private-pilot.yaml provisions the host only, using a subnet with outbound Internet access, IMDSv2 and an instance role for Session Manager. No inbound ports are permitted. Install Docker with Compose v2.39.4 and Buildx. Place the reviewed checkout at /opt/nirantar. From that directory as root run

```sh
docker build -t nirantar-web:pilot apps/web
docker build -t nirantar-python:restricted -f deploy/aws/Dockerfile.pilot .
bash deploy/aws/start.sh
```

The launcher generates secrets locally on first use and runs the database migrations. Keep deploy/.env private. Never run the production Compose configuration by itself here. The private overlay shares the Keycloak network namespace to preserve the loopback issuer. When recreating Keycloak also recreate the API and web containers. A production rollout requires separate TLS origins, tested off-host restores, email identity verification, operator provisioning, reviewed dependency advisories, provider configuration and operational controls.
