# Recovery Engine release criteria

## Public surface

Use the AWS public artifact workflow on main. It exports only marketing and synthetic examples. It builds without an AWS identity, checks production npm dependencies, hashes the ZIP and exercises a fresh extraction. A candidate is never a deployment. Require green CI and scan the downloaded archive before promotion. Do not deploy Python or private records to Amplify.

Use a protected GitHub environment before granting any cloud role. Limit trust to the exact repository and protected environment, audience sts.amazonaws.com. Scope any deployment role to the existing public app main branch, with job read, create-deployment and start-deployment only. Never grant the EC2 pilot role to a public-site job. No role or deployment permission is provisioned by this document.

Keep the previous working ZIP outside Git and record its SHA-256. Compare the downloaded file against site.sha256 and the candidate run SHA. Upload only that ZIP. After job success verify the homepage, nested service and access pages, assets and demo against the direct Amplify hostname. If unhealthy, redeploy the previous verified ZIP and repeat the browser tests. A failed job is not proof the previous site is still healthy.

## Private boundary

The private overlay only accepts a signed access token for the configured operator subject, dashboard client and API audience. The read-only operator check also requires verified email and signed amr containing pwd plus otp or hwk. Configure and test those claims in Keycloak before enabling any operator. Missing claims deny access. Do not grant a subject by matching an unverified email. The platform key remains a separate server-side requirement.

The public site cannot onboard merchants. In a private synthetic environment register through Keycloak, create a fictional business, select recurring billing or receivables and inspect the empty queues. Stop before provider credentials. For an authorized pilot require provider account binding, a read-only import, signed raw webhook ingestion, current provider fetch and reconciliation to a test bank statement. Approve messaging and financial execution separately after permission, opt-out, replay and rollback tests. An approved reminder is never payment evidence.

## Cost and capacity

The Mumbai instance must stay stopped without a bounded allocation. At the observed rates, 80 GB gp3 costs $7.296/month. One 8.21 GiB snapshot at $0.05/GB-month adds about $0.41 if fully billed. Incremental snapshots vary. An illustrative 10 GB served and 0.1 GB stored add $1.50 and $0.0023 before credits. Allow $0.50 for 1 GB of logs as a planning assumption, not a quote. This gives about $9.71 per 30 days ($0.32/day). Four hours per day at $0.10075/hour plus $0.005/hour for one public IPv4 adds $12.69/month. Excludes taxes, repeat backups, builds, NAT, paid email and other transfer. Check gross spend and plan expiry before boot. The tracking budget is neither an alert nor a cap.

For load tests use separate test tenants, bounded concurrency and isolated queues. Record ingestion p95, duplicate count, verification backlog age, CPU, memory and per-tenant saturation. Partition workers by merchant and provider, preserve idempotency across restart and cap outstanding requests per merchant. Increase workers only when queue age rises while database latency and provider quotas allow it. Use keyset pagination and tenant-prefixed indexes verified with query plans. Never reuse cached payment state for execution.

## Regulatory review before activation

Review current applicability and effective dates with counsel. [RBI payment data storage](https://www.rbi.org.in/Scripts/FS_Notification.aspx?Id=11244&Mode=0&fn=9), [MeitY notifications](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf), [TRAI sender guidance](https://trai.gov.in/advice-to-senders) and [Razorpay webhook validation](https://razorpay.com/docs/webhooks/validate-test/) inform data location, retention, notice, sender registration, consent, replay and ordering reviews. Hosting in Mumbai alone proves none of these controls.
