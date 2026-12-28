# Windows workspace review

Use fictional business details only. This profile uses the existing local Docker development services, Python virtual environment, built Next.js app and configured local dashboard client in apps/web/.env.local. It does not deploy the merchant application to Hugging Face.

From the repository root in PowerShell with Docker Desktop running, start the local dependencies and wait for PostgreSQL to accept connections.

```powershell
docker compose up -d postgres redis keycloak
.\scripts\workspace.ps1
```

Once the API reports ready at http://127.0.0.1:18087/ready, use a second PowerShell terminal from the root.

```powershell
Set-Location apps/web
node scripts/focus-local.mjs --empty-review
```

If there is no standalone build, run npm.cmd ci and npm.cmd run build in apps/web before starting the frontend. Never rebuild over a running frontend.

Open http://localhost:3010/login using localhost for the registered callback. Use a local Keycloak test identity. Complete onboarding with a fictional business, then inspect Setup. The database starts empty and retains your setup between API restarts. The web process rotates its session key at startup, so sign back in after restarting it.

The API permits authenticated business creation and read routes, with platform access blocked. The web launcher clears privileged keys. No payment or outreach workers start. Do not expose these development services to the internet.

Stop each foreground server with Ctrl+C. Preserve the local PostgreSQL volume and the original Windows account's protected key file at %LOCALAPPDATA%\Nirantar\workspace-review-v1.xml. The launcher refuses to regenerate missing keys for an existing database. Do not commit or share the key file.

For an isolated test identity with no existing business, run node e2e/v10-login.mjs --empty in apps/web with the local test configuration. Restart the API with the same launcher and run node e2e/v10-login.mjs --persisted to verify saved setup, admin denial and logout. The first test creates a fictional business.
