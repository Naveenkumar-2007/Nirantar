# V8 acceptance record

Use the [route and contract inventory](revenue-in-focus.md) and [local startup procedure](focus-local.md). The 23-page proposal informs scope. Backend contracts and recorded outcomes determine readiness.

|Entry|Data and permission|Acceptance|
|---|---|---|
|/welcome, product and solution routes|Public static catalogue and synthetic client state|Three input paths, eight cases, keyboard and deep-linked sector selection. No merchant fetch.|
|/welcome/demo|Browser-local synthetic case engine|Scheduled retry holds, approval separate from capture, opt-out stops contact, partial balance and unmatched credit visible. Reset and exit.|
|/login → /auth/login → /auth/callback|Keycloak dashboard client on localhost port 3010, authorization code with PKCE, encrypted flow cookie, state and nonce|Preserve exact origin. Test invalid callback, registration, sign-in, reset entry and logout.|
|/ and /setup|/v1/overview, /v1/today, /v1/onboarding and authenticated tenant settings|Review unconnected tenant separately from seeded demo. No success without import evidence.|
|/recovery, /approvals, /audit, /settlements|Tenant identity, policy decisions and provider records per linked inventory|No external execution. Check selected backend suites and merchant read paths.|
|/platform|Explicit operator subject and platform configuration|Deny merchant. No privileged credentials in local launcher.|

Priority order is isolation and auth, public journey, service evidence and browser verification. Hero uses a blank-screen photo with HTML devices. Services and sectors use separate original photographs. The character remains a Cycles render sequence. Sector controls map business problems to the corresponding service instead of claiming all agent contracts are live.

Navigation reference [Razorpay Agent Studio](https://razorpay.com/agent-studio/). Identity customization follows [Keycloak themes](https://www.keycloak.org/ui-customization/themes).

## Evidence and run instructions

[Local startup](focus-local.md) describes the three processes. Ports 3459 and 3010 use separate local processes. Sign-in switches origin before the encrypted flow cookie is set. The local realm returned only http://localhost:3010/auth/callback and the web origin http://localhost:3010 for nirantar-dashboard. Login uses S256, state and nonce. The production deployment still requires an HTTPS origin, production keys, secure cookies and a configured trusted issuer.

The development Compose configuration mounts infra/themes/nirantar. The imported realm selects that theme for new environments. For an existing local realm, after mounting the theme run the following from the repository root. This changes login branding for the nirantar realm, including other clients using its default theme. To undo, restore its prior loginTheme value. The checked local realm previously used the Keycloak default.

```powershell
docker cp scripts/focus-theme.sh nirantar-keycloak-1:/tmp/focus-theme.sh
docker exec nirantar-keycloak-1 sh /tmp/focus-theme.sh
```

The empty organization check uses the same local test OIDC account with a freshly migrated database, no seed, no external credentials, no worker and no provider setup. Stop the two dashboard processes before using port 3010 for this separate run. Never use these disposable local keys or databases for a real business. In separate terminals run the first command at repository root and the others from apps/web.

```powershell
.venv/Scripts/python.exe scripts/focus_local.py --empty-review
node scripts/focus-local.mjs --empty-review
node e2e/v8-session.mjs --empty
```

The empty test creates one organization. Stop both temporary processes and restore the demo launchers in focus-local.md afterward. No data from the temporary database is merged. The empty run captured /onboarding, /services?start=1, / and /setup. Both test processes for that run have been stopped. The normal seeded demo is running.

### Recorded browser checks

Run the standard checks in focus-local.md plus the following from apps/web with the seeded launchers. The gallery also uses the initial before images, screenshots from the empty review and MP4 exports of the WebM recordings.

```powershell
node e2e/v8-session.mjs
node e2e/v8-tour.mjs
node e2e/v8-walkthrough.mjs
node e2e/v8-merchant.mjs
foreach ($clip in 'scroll','tour-1440','tour-390','walkthrough','merchant') {
  ffmpeg -i "build/v8/$clip.webm" -c:v libx264 -an -crf 18 -pix_fmt yuv420p -movflags +faststart "build/v8/$clip.mp4"
}
node e2e/v8-gallery.mjs
```

### Scope and remaining dependencies

- Public story and controls use browser-local deterministic examples. Failure Triage, Contact Arbiter, Compliance Guardian and Verifier map to the Python contracts in src/nirantar/agents/specs.py. No live model, MCP tool, A2A call or external payment execution occurs in these examples.
- The role-aware API and authenticated read paths remain in the existing product. See the linked matrix for uncovered actions. The merchant sign-in, invalid callback, logout, tenant creation and denial of /platform were exercised. Privileged operator workflows and every reviewer role have not been accepted.
- Real histories, signature validation with live merchant credentials, sender permissions, settlement matching with a real bank and merchant-specific model validation remain open. No email reset delivery, verification mail or MFA challenge was triggered. No credentials were entered in the provider setup. No deployments or live transactions.
- The hero and sectors have photographic sets, HTML overlays and state animation. They do not have independently rendered moving cameras. Cycles frames 88–127 add keyed elbow, paw, ear, brow and face motion. Physical cloth and full anatomical rigging remain incomplete. Review files in apps/web/build/v8 are local build artifacts.
- Selected tests passed 164 plus 46 Python and nine Node tests. One data-sync case was excluded and one external LLM test skipped. Production build, ESLint, TypeScript, Ruff on scripts/focus_local.py and git diff --check passed. No full repository run or device lab result is claimed.
