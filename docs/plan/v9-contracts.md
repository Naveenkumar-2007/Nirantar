# V9 FastAPI contract index

Direct path references in page directories only. Shared clients and dynamic paths require tracing. A prefix marks a potential match. A declared handler does not establish live readiness. See the V9 review for browser coverage, data sources, errors and gaps.

|Screen candidates|Method and path|Input fields or arguments|Dependencies|Source line|
|---|---|---|---|---|
|Trace client|GET /health|—|services|[health](../../src/nirantar/api/app.py#L285)|
|Trace client|GET /ready|—|services|[ready](../../src/nirantar/api/app.py#L303)|
|Trace client|GET /version|—|Inspect handler|[version](../../src/nirantar/api/app.py#L316)|
|/, /experiments|GET /v1/overview|—|read_transaction|[overview](../../src/nirantar/api/app.py#L321)|
|/debits|GET /v1/debits|status: str &#124; None, limit: int, cursor: str &#124; None|read_transaction|[debits](../../src/nirantar/api/app.py#L327)|
|/debits/[id]|GET /v1/debits/{debit_id}|debit_id: str|tenant_conn|[debit_detail](../../src/nirantar/api/app.py#L333)|
|/customers, /receivables|GET /v1/customers|limit: int, cursor: str &#124; None|tenant_conn|[customers](../../src/nirantar/api/app.py#L340)|
|/customers/[id]|GET /v1/customers/{customer_id}|customer_id: str|require(Permission.READ), tenant_conn|[customer_detail](../../src/nirantar/api/app.py#L345)|
|/conversations|GET /v1/conversations|limit: int|tenant_conn|[conversation_list](../../src/nirantar/api/app.py#L353)|
|/conversations|GET /v1/conversations/{customer_id}|customer_id: str|require(Permission.READ), tenant_conn|[conversation_thread](../../src/nirantar/api/app.py#L358)|
|/conversations|POST /v1/conversations/{customer_id}/reply|customer_id: str, body: OperatorReplyBody (text)|require(Permission.CUSTOMERS_WRITE), services|[conversation_reply](../../src/nirantar/api/app.py#L371)|
|/customers/[id], /plans|GET /v1/plans|—|tenant_conn|[plans_list](../../src/nirantar/api/app.py#L390)|
|/customers/[id], /plans|POST /v1/plans|body: PlanIn (name, amount_rupees, interval, collection_method, description)|require(Permission.SUBSCRIPTIONS_WRITE), services|[plans_create](../../src/nirantar/api/app.py#L396)|
|/customers, /receivables|POST /v1/customers|body: CustomerIn (name, phone, email, language, reference, whatsapp_consent, consent_source)|require(Permission.CUSTOMERS_WRITE), services|[customers_create](../../src/nirantar/api/app.py#L415)|
|Trace client|POST /v1/customers/import|body: ImportIn (csv, dry_run)|require(Permission.CUSTOMERS_WRITE), services|[customers_import](../../src/nirantar/api/app.py#L441)|
|Trace client|POST /v1/subscriptions|body: EnrollIn (customer_id, plan_id, start_on)|require(Permission.SUBSCRIPTIONS_WRITE), services|[subscriptions_enroll](../../src/nirantar/api/app.py#L466)|
|Trace client|POST /v1/subscriptions/{subscription_id}/cancel|subscription_id: str|require(Permission.SUBSCRIPTIONS_WRITE), services|[subscriptions_cancel](../../src/nirantar/api/app.py#L486)|
|/debits/[id]|POST /v1/debits/{debit_id}/payment-request|debit_id: str, send: bool|require(Permission.SUBSCRIPTIONS_WRITE), services|[debit_payment_request](../../src/nirantar/api/app.py#L501)|
|Trace client|POST /v1/payments/check|—|require(Permission.SUBSCRIPTIONS_WRITE), services|[payments_check](../../src/nirantar/api/app.py#L517)|
|/pay/[token]|GET /v1/public/pay/{token}|token: str|services|[pay_view](../../src/nirantar/api/app.py#L536)|
|/pay/[token]|POST /v1/public/pay/{token}/confirm|token: str, body: CheckoutConfirmIn (razorpay_order_id, razorpay_payment_id, razorpay_signature)|services|[pay_confirm](../../src/nirantar/api/app.py#L546)|
|/receivables, /services, /services/[slug]|POST /v1/invoices|body: InvoiceIn (customer_id, number, amount_rupees, issued_on, due_on, description)|require(Permission.SUBSCRIPTIONS_WRITE), services|[invoices_create](../../src/nirantar/api/app.py#L559)|
|/receivables, /services, /services/[slug]|GET /v1/invoices|status: str &#124; None|tenant_conn|[invoices_list](../../src/nirantar/api/app.py#L583)|
|Trace client|GET /v1/invoices/{invoice_id}|invoice_id: str|tenant_conn|[invoice_detail](../../src/nirantar/api/app.py#L600)|
|Trace client|POST /v1/invoices/{invoice_id}/send|invoice_id: str|require(Permission.SUBSCRIPTIONS_WRITE), services|[invoice_send](../../src/nirantar/api/app.py#L622)|
|Trace client|POST /v1/invoices/{invoice_id}/dispute|invoice_id: str, body: InvoiceStatusIn (reason)|require(Permission.SUBSCRIPTIONS_WRITE), services|[invoice_dispute](../../src/nirantar/api/app.py#L649)|
|Trace client|POST /v1/invoices/{invoice_id}/resolve|invoice_id: str|require(Permission.SUBSCRIPTIONS_WRITE), services|[invoice_resolve](../../src/nirantar/api/app.py#L656)|
|Trace client|POST /v1/invoices/{invoice_id}/write-off|invoice_id: str, body: InvoiceStatusIn (reason)|require(Permission.APPROVALS_DECIDE), services|[invoice_write_off](../../src/nirantar/api/app.py#L661)|
|Trace client|POST /webhooks/exotel/{tenant_id}|tenant_id: str, request: Request|Inspect handler|[exotel_status](../../src/nirantar/api/app.py#L731)|
|Trace client|POST /webhooks/exotel-sms/{tenant_id}|tenant_id: str, request: Request|Inspect handler|[exotel_sms_status](../../src/nirantar/api/app.py#L790)|
|/|GET /v1/today|—|tenant_conn|[today_view](../../src/nirantar/api/app.py#L812)|
|/payment-health, /services, /services/[slug]|GET /v1/payment-health|days: int|tenant_conn|[payment_health](../../src/nirantar/api/app.py#L816)|
|/reports|GET /v1/recovery/failure-report|days: int|require(Permission.AUDIT_READ), tenant_conn|[recovery_failure_report](../../src/nirantar/api/app.py#L850)|
|/, /recovery, /services, /services/[slug]|GET /v1/recovery/queue|min_risk: float|tenant_conn|[recovery_queue](../../src/nirantar/api/app.py#L864)|
|/recovery|POST /v1/recovery/plan|body: BatchItemsIn (item_ids)|require(Permission.AGENTS_OPERATE), services|[recovery_plan](../../src/nirantar/api/app.py#L871)|
|/recovery|POST /v1/recovery/batches|body: BatchLaunchIn (name, holdout_pct, window_days)|require(Permission.AGENTS_OPERATE), services|[recovery_launch](../../src/nirantar/api/app.py#L883)|
|/approvals/voice-claims|GET /v1/finance/voice-payment-claims|limit: int, offset: int|require(Permission.APPROVALS_DECIDE), tenant_conn|[review_voice_claims](../../src/nirantar/api/app.py#L925)|
|Trace client|POST /v1/finance/payments/{payment_id}/recheck|payment_id: str, snapshot_id: str &#124; None|require(Permission.APPROVALS_DECIDE), services, tenant_conn|[recheck_payment](../../src/nirantar/api/app.py#L933)|
|/settlements|GET /v1/finance/settlements|year: int, month: int|require(Permission.READ), services|[settlement_report](../../src/nirantar/api/app.py#L988)|
|Trace client|POST /v1/finance/settlements/snapshots|year: int, month: int|require(Permission.APPROVALS_DECIDE), services|[settlement_snapshot](../../src/nirantar/api/app.py#L1004)|
|Trace client|GET /v1/finance/settlements/snapshots/{snapshot_id}|snapshot_id: str|tenant_conn|[saved_settlement](../../src/nirantar/api/app.py#L1020)|
|Trace client|POST /v1/finance/settlements/snapshots/{snapshot_id}/match-bank|snapshot_id: str, body: BankMatchIn (credits, statement_csv, approved_splits, evidence_ref)|require(Permission.APPROVALS_DECIDE), tenant_conn|[match_bank](../../src/nirantar/api/app.py#L1028)|
|/services, /services/[slug]|GET /v1/finance/settlements/bank-review|limit: int, offset: int|require(Permission.APPROVALS_DECIDE), tenant_conn|[bank_review](../../src/nirantar/api/app.py#L1077)|
|Trace client|GET /v1/finance/settlements/snapshots/{snapshot_id}/bank-comparisons|snapshot_id: str, limit: int, offset: int|require(Permission.APPROVALS_DECIDE), tenant_conn|[comparisons](../../src/nirantar/api/app.py#L1086)|
|Trace client|GET /v1/cases|status: Literal['open', 'waiting', 'escalated', 'resolved', 'closed'] &#124; None, limit: int|tenant_conn|[operation_cases](../../src/nirantar/api/app.py#L1099)|
|Trace client|POST /v1/cases/{case_id}/release-contact-hold|case_id: str, body: HoldReviewIn (evidence_ref)|require(Permission.APPROVALS_DECIDE), tenant_conn|[review_hold](../../src/nirantar/api/app.py#L1109)|
|Trace client|POST /v1/cases/{case_id}/assign|case_id: str, body: CaseAssignmentIn (assignee, expected_assignee, note)|require(Permission.AGENTS_OPERATE), tenant_conn|[assign_case](../../src/nirantar/api/app.py#L1122)|
|Trace client|GET /v1/actions/uncertain|—|tenant_conn|[uncertain_actions](../../src/nirantar/api/app.py#L1135)|
|Trace client|POST /v1/actions/{action_id}/resolve|action_id: str, body: ActionResolutionIn (outcome, evidence_ref, provider_ref)|require(Permission.APPROVALS_DECIDE), tenant_conn|[resolve_action](../../src/nirantar/api/app.py#L1144)|
|/recovery|GET /v1/recovery/batches|—|tenant_conn|[recovery_batches](../../src/nirantar/api/app.py#L1156)|
|/recovery, /recovery/batches/[id]|GET /v1/recovery/batches/{batch_id}|batch_id: str|require(Permission.READ), tenant_conn|[recovery_batch](../../src/nirantar/api/app.py#L1162)|
|/recovery, /recovery/batches/[id]|POST /v1/recovery/batches/{batch_id}/costs|batch_id: str, body: BatchCostIn (channel_minor, inference_minor, operator_minor, evidence_sha256, replaces)|require(Permission.APPROVALS_DECIDE), tenant_conn|[attest_costs](../../src/nirantar/api/app.py#L1179)|
|/recovery, /recovery/batches/[id]|GET /v1/recovery/batches/{batch_id}/export.csv|batch_id: str|require(Permission.READ), tenant_conn|[recovery_export](../../src/nirantar/api/app.py#L1210)|
|/recovery, /recovery/batches/[id]|POST /v1/recovery/batches/{batch_id}/stop|batch_id: str|require(Permission.AGENTS_OPERATE), services|[recovery_stop](../../src/nirantar/api/app.py#L1223)|
|/agents|GET /v1/agents/activity|limit: int, cursor: str &#124; None, agent: str &#124; None|tenant_conn|[activity](../../src/nirantar/api/app.py#L1249)|
|/approvals, /services/[slug]|GET /v1/approvals|status: str|tenant_conn|[approvals](../../src/nirantar/api/app.py#L1254)|
|/approvals|POST /v1/approvals/{approval_id}/decide|approval_id: str, body: DecideIn (grant, note)|require(Permission.APPROVALS_DECIDE), services|[decide_approval](../../src/nirantar/api/app.py#L1258)|
|/experiments|GET /v1/experiments/{experiment_id}|experiment_id: str|require(Permission.READ), tenant_conn|[experiment](../../src/nirantar/api/app.py#L1285)|
|/compliance|GET /v1/compliance|days: int|tenant_conn|[compliance](../../src/nirantar/api/app.py#L1290)|
|/compliance|GET /v1/compliance/policies|—|require(Permission.READ)|[policies](../../src/nirantar/api/app.py#L1294)|
|/audit, /services/[slug]|GET /v1/audit|limit: int|require(Permission.AUDIT_READ), tenant_conn|[audit](../../src/nirantar/api/app.py#L1308)|
|/audit|GET /v1/audit/verify|—|require(Permission.AUDIT_READ), tenant_conn|[audit_verify](../../src/nirantar/api/app.py#L1313)|
|/models/benchmarks|GET /v1/models|—|require(Permission.READ)|[models](../../src/nirantar/api/app.py#L1321)|
|Trace client|POST /v1/assistant/ask|body: AskIn (question)|require(Permission.READ), services|[ask](../../src/nirantar/api/app.py#L1331)|
|Trace client|POST /v1/copilot/ask|body: AskIn (question)|require(Permission.READ), services|[copilot_ask](../../src/nirantar/api/app.py#L1349)|
|Trace client|GET /v1/ai/usage|—|read_transaction|[ai_usage](../../src/nirantar/api/app.py#L1361)|
|/automations, /services/[slug]|GET /v1/settings|—|require(Permission.READ), tenant_conn|[get_settings](../../src/nirantar/api/app.py#L1371)|
|/automations|GET /v1/settings/{namespace}/history|namespace: str|tenant_conn, require(Permission.READ)|[settings_history](../../src/nirantar/api/app.py#L1383)|
|/automations|PUT /v1/settings/{namespace}|namespace: str, body: SettingsIn (value, reason, expected_version)|require(Permission.POLICY_ADMIN), services|[put_settings](../../src/nirantar/api/app.py#L1390)|
|/, /approvals, /choose-business, /onboarding, /services, /settings|GET /v1/me|—|current_identity|[me](../../src/nirantar/api/app.py#L1407)|
|/onboarding|POST /v1/businesses|body: BusinessIn (website, monthly_transactions, use_case, name, segment)|current_identity, services|[create_business](../../src/nirantar/api/app.py#L1411)|
|/, /services, /services/[slug], /setup|GET /v1/onboarding|—|require(Permission.READ), services|[onboarding_state](../../src/nirantar/api/app.py#L1434)|
|/setup|POST /v1/onboarding/razorpay|body: RazorpayKeysIn (key_id, key_secret)|require(Permission.TENANT_ADMIN), services|[onboarding_razorpay](../../src/nirantar/api/app.py#L1441)|
|/setup|POST /v1/onboarding/import|—|require(Permission.TENANT_ADMIN), services|[onboarding_import](../../src/nirantar/api/app.py#L1459)|
|/settings/team|GET /v1/team|—|require(Permission.READ), services|[team_list](../../src/nirantar/api/app.py#L1488)|
|Trace client|GET /v1/team/api-keys|—|require(Permission.TENANT_ADMIN), tenant_conn|[team_api_keys](../../src/nirantar/api/app.py#L1494)|
|Trace client|POST /v1/team/api-keys/{key_id}/rotate|key_id: str|require(Permission.TENANT_ADMIN), tenant_conn|[replace_api_key](../../src/nirantar/api/app.py#L1502)|
|Trace client|DELETE /v1/team/api-keys/{key_id}|key_id: str|require(Permission.TENANT_ADMIN), tenant_conn|[remove_api_key](../../src/nirantar/api/app.py#L1515)|
|Trace client|DELETE /v1/team/members/{user_sub}|user_sub: str|require(Permission.TENANT_ADMIN), services|[remove_team_member](../../src/nirantar/api/app.py#L1526)|
|/settings/team|POST /v1/team/invites|body: InviteIn (email, role)|require(Permission.TENANT_ADMIN), services|[team_invite](../../src/nirantar/api/app.py#L1539)|
|/settings/team|DELETE /v1/team/invites/{invite_id}|invite_id: str|require(Permission.TENANT_ADMIN), services|[team_revoke_invite](../../src/nirantar/api/app.py#L1554)|
|Trace client|GET /webhooks/whatsapp|request: Request|Inspect handler|[whatsapp_verify](../../src/nirantar/api/app.py#L1564)|
|Trace client|POST /webhooks/whatsapp|request: Request|services|[whatsapp_webhook](../../src/nirantar/api/app.py#L1576)|
|/connect/mcp|GET /v1/mcp/requests/{request_id}|request_id: str|require(Permission.READ), services|[mcp_request](../../src/nirantar/api/app.py#L1604)|
|/connect/mcp|POST /v1/mcp/requests/{request_id}/decide|request_id: str, body: ConsentIn (approve, scopes)|require(Permission.TENANT_ADMIN), services|[mcp_decide](../../src/nirantar/api/app.py#L1615)|
|/connect/mcp|GET /v1/mcp/grants|—|require(Permission.READ), services|[mcp_grants](../../src/nirantar/api/app.py#L1635)|
|/connect/mcp|DELETE /v1/mcp/grants/{grant_id}|grant_id: str|require(Permission.TENANT_ADMIN), services|[mcp_revoke](../../src/nirantar/api/app.py#L1640)|
|Trace client|POST /v1/a2a/partners|body: PartnerIn (name)|require(Permission.TENANT_ADMIN), services|[a2a_add_partner](../../src/nirantar/api/app.py#L1652)|
|Trace client|GET /v1/a2a/partners|—|tenant_conn|[a2a_partners](../../src/nirantar/api/app.py#L1669)|
|Trace client|DELETE /v1/a2a/partners/{principal_id}|principal_id: str|require(Permission.TENANT_ADMIN), services|[a2a_remove_partner](../../src/nirantar/api/app.py#L1680)|
|/setup/events|GET /v1/events/dead-letters|—|require(Permission.READ), tenant_conn|[tenant_dead_letters](../../src/nirantar/api/app.py#L1693)|
|Trace client|POST /v1/events/dead-letters/{event_id}/replay|event_id: str, body: ReplayIn (reason)|require(Permission.AGENTS_OPERATE), services|[replay_dead_letter](../../src/nirantar/api/app.py#L1700)|
|/automations|GET /v1/learned|—|require(Permission.READ), tenant_conn|[get_learned](../../src/nirantar/api/app.py#L1726)|
|/automations|POST /v1/learned/refresh|—|require(Permission.POLICY_ADMIN), services|[refresh_learned](../../src/nirantar/api/app.py#L1736)|
|/automations/templates, /services/[slug]|GET /v1/templates|—|require(Permission.READ), tenant_conn|[list_templates](../../src/nirantar/api/app.py#L1742)|
|/automations/templates, /services/[slug]|POST /v1/templates|body: TemplateProposalIn (key, language, body)|require(Permission.POLICY_ADMIN), services|[propose_template](../../src/nirantar/api/app.py#L1748)|
|/automations/templates|POST /v1/templates/{key}/{language}/{version}/decide|key: str, language: str, version: int, body: DecideIn (grant, note)|require(Permission.APPROVALS_DECIDE), services|[decide_template](../../src/nirantar/api/app.py#L1758)|
|/data|GET /v1/data/health|—|require(Permission.READ), tenant_conn|[data_health](../../src/nirantar/api/app.py#L1772)|
|/data|GET /v1/data/runs|limit: int|require(Permission.READ), tenant_conn|[data_runs](../../src/nirantar/api/app.py#L1779)|
|/data|POST /v1/data/sync|background: BackgroundTasks|require(Permission.INTEGRATIONS_ADMIN), services|[data_sync](../../src/nirantar/api/app.py#L1789)|
|/models|GET /v1/ml/models|—|require(Permission.READ), tenant_conn|[tenant_models](../../src/nirantar/api/app.py#L1810)|
|/models|POST /v1/ml/models/{version}/retire|version: str, body: RetireIn (reason)|require(Permission.POLICY_ADMIN), services|[retire_model](../../src/nirantar/api/app.py#L1835)|
|/models|POST /v1/ml/train|background: BackgroundTasks|require(Permission.POLICY_ADMIN), services|[train_now](../../src/nirantar/api/app.py#L1846)|
|/retention, /services, /services/[slug]|GET /v1/retention/overview|—|require(Permission.READ), tenant_conn|[retention_overview](../../src/nirantar/api/app.py#L1872)|
|/retention|POST /v1/retention/refresh|background: BackgroundTasks|require(Permission.POLICY_ADMIN), services|[retention_refresh](../../src/nirantar/api/app.py#L1912)|
|Trace client|POST /webhooks/{provider_name}/{tenant_id}|provider_name: str, tenant_id: str, request: Request|services|[webhook](../../src/nirantar/api/app.py#L1948)|
|/platform|GET /platform/health|—|[Depends(platform_admin)], services|[platform_health](../../src/nirantar/api/app.py#L1969)|
|/platform|GET /platform/tenants|—|[Depends(platform_admin)], services|[platform_tenants](../../src/nirantar/api/app.py#L1994)|
|/platform|GET /platform/dead-letters|—|[Depends(platform_admin)], services|[dead_letters](../../src/nirantar/api/app.py#L2005)|
|Trace client|GET /voice/softphone|—|Inspect handler|[softphone](../../src/nirantar/api/app.py#L724)|
