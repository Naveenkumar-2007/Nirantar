# Nirantar public sandbox

[Open Nirantar](https://naveen-2007-atmosiq-weather.hf.space/) · [Replay a renewal](https://naveen-2007-atmosiq-weather.hf.space/welcome/demo/) · [Check runtime flags](https://naveen-2007-atmosiq-weather.hf.space/ready)

The existing Space is Naveen-2007/atmosiq-weather. The address preserves its original name. Deployment 2500bb075fc94c5ca508f06a33faadd4f6a5ed64 replaced the weather tree in a single commit. Its parent is the original weather version. See the [release guide](v1.md) for build, browser tests and rollback.

The public image serves a Next.js export and a stateless FastAPI policy evaluator on port 7860. No persistent database, OIDC callback, admin, payment handler or messaging service is installed. Do not configure production keys. The private environment requires separate provisioning and exact origin registration.

The GitHub workflow builds the allowlisted directory for review only. Never run the legacy whole-application uploader against this Space. From a clean checkout, build with deploy/showcase/prepare.py and test the resulting image. Check that the revision matches the checkout. Scan the export for secrets and inspect its file list before publishing. Use an authenticated Hugging Face Hub commit against the expected parent on main. Upload only bundle contents, retain .gitattributes, and review obsolete paths before deleting any. Wait until the runtime SHA equals the commit and the app is RUNNING. Run the Playwright verification from apps/web.

```powershell
node e2e/space-release.mjs https://naveen-2007-atmosiq-weather.hf.space (git rev-parse HEAD)
```

A successful simulation exercises policy decisions on fixed inputs. It does not contact a payment provider, establish settlement or attribute revenue.
