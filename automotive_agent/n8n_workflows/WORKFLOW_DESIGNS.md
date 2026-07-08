# Automotive Support — n8n Workflow Designs

**5 Deterministic Automation Use Cases**
**Target:** Self-hosted n8n on ECS Fargate / Hetzner (eu-central-1)
**Status:** Design phase — implement after the API access confirmed

---

## WF#1: Order Ingestion Automation

**Purpose:** Receive orders from the Portal / API → validate → transform → push to ERP/Order System

```
[Webhook Trigger]
    │  POST /webhook/order-ingest
    ▼
[Validate Payload]
    │  ┌─ Missing fields → Return 400 with details
    │  └─ Valid → Continue
    ▼
[Data Transform]
    │  Map incoming JSON → ERP schema
    │  (n8n Code/Set node — replaces what Groovy does in SAP CPI)
    ▼
[Enrichment]
    │  Look up customer details, vehicle VIN, pricing from DB/API
    ▼
[Decision: New vs Change]
    │  ┌─ New order → Push to ERP Order Creation API
    │  └─ Change → Push to ERP Order Update API
    ▼
[Log + Notify]
    │  ┌─ Success → Log + notify customer (email/SMS)
    │  └─ Fail → Log + alert the operations team
    ▼
[Return Result to LangGraph Agent]
```

**n8n Nodes:** Webhook → IF → Code → HTTP Request (x2) → Switch → Set → Email → Respond to Webhook

---

## WF#2: Outlet Change Request Workflows

**Purpose:** Process outlet/dealership information change requests with approval chain

```
[Webhook Trigger]
    │  POST /webhook/outlet-change
    ▼
[Parse Request]
    │  Extract: outlet_id, field_to_change, new_value, requester
    ▼
[Validation]
    │  ┌─ Invalid outlet_id → Return error
    │  └─ Valid → Continue
    ▼
[Approval Flow]
    │  ┌─ Low-risk change → Auto-approve → Update DMV/Outlet DB
    │  └─ High-risk change → Send approval email to manager
    │       └─ Wait for webhook callback (approved/rejected)
    ▼
[Execute Change]
    │  Update outlet management system
    ▼
[Notify]
    │  └─ Email requester with result
    │  └─ Log to audit trail
    ▼
[Return to LangGraph Agent]
```

**n8n Nodes:** Webhook → Code → Switch → HTTP Request → Wait → Webhook → Email → Respond

---

## WF#3: Product/PNO18 Change Automation

**Purpose:** Process product changes (PNO18 = Product Number Organization 18 — the's product catalog code system)

```
[Webhook Trigger]
    │  POST /webhook/product-change
    ▼
[Validate PNO18 Code]
    │  ┌─ Invalid → Return error
    │  └─ Valid → Fetch current product data
    ▼
[Change Impact Analysis]
    │  ┌─ Check: pricing, inventory, active orders, configurations
    │  └─ Generate impact report
    ▼
[Decision]
    │  ┌─ No active dependencies → Auto-approve
    │  └─ Active dependencies → Flag for human review
    ▼
[Propagate Changes]
    │  ┌─ Update PDM (Product Data Management)
    │  ├─ Update SAP material master
    │  ├─ Update configurator system
    │  └─ Update pricing system
    ▼
[Notify Stakeholders]
    │  └─ Email affected teams (sales, production, supply chain)
    ▼
[Return to LangGraph Agent]
```

**n8n Nodes:** Webhook → Code → HTTP Request (x3) → Switch → HTTP Request (x4) → Email → Respond

---

## WF#4: SIM Activation & Unpairing

**Purpose:** Manage vehicle SIM lifecycle via Vodafone IoT API
**⚠️ Needs:** Vodafone IoT API credentials + API endpoint from the/Joerg/Hido

```
[Webhook Trigger — from LangGraph Agent]
    │  POST /webhook/sim-lifecycle
    │  Body: { action: "activate"|"deactivate"|"pair"|"unpair"|"status",
    │          vin: "...", sim_type: "esim"|"physical" }
    ▼
[Validate VIN]
    │  ┌─ Invalid VIN format → Return error
    │  └─ Valid → Look up vehicle in the system
    ▼
[Check Existing SIM Status]
    │  GET Vodafone IoT API → Current SIM state
    ▼
[Decision]
    │  ┌─ Status matches requested action → Inform user already done
    │  └─ Action needed → Execute
    │
    │  ⚠️ STATE MACHINE (no invalid transitions):
    │    activate  → Only if currently deactivated
    │    deactivate → Only if currently active
    │    pair      → Only if unpaired
    │    unpair    → Only if paired
    │    status    → Always allowed
    ▼
[Call Vodafone IoT API]
    │  POST /api/sim/{action} — with vehicle SIM profile ID
    │  ⚠️ EU endpoint only (GDPR — no data leaves EU)
    ▼
[Wait for Confirmation]
    │  Poll Vodafone for status change (max 60s)
    ▼
[Log + Notify]
    │  ┌─ Success → Update the internal system + notify user
    │  └─ Fail → Alert the Ops + return error to agent
    ▼
[Return to LangGraph Agent]
```

**n8n Nodes:** Webhook → Code → HTTP Request (Vodafone GET) → Switch → HTTP Request (Vodafone POST) → Wait → HTTP Request → Set → Respond

---

## WF#5: Cross-System Data Consistency Monitor

**Purpose:** Scheduled reconciliation between systems (SIM DB, Order system, CRM, ERP)
**Trigger:** Cron (every 4-6 hours or daily)

```
[Cron Trigger]
    │  every 6 hours
    ▼
[Fetch Data from All Systems]
    │  ┌─ SIM/Vodafone DB — active SIM list
    │  ├─ Order System — active orders
    │  ├─ CRM — customer records
    │  └─ ERP — billing data
    ▼
[Compare & Detect Discrepancies]
    │  ┌─ SIM active in Vodafone but not in the DB → Flag
    │  ├─ Order in ERP but not in Order system → Flag
    │  ├─ Billing mismatch → Flag
    │  └─ Orphan records → Flag
    ▼
[Generate Report]
    │  ┌─ 0 discrepancies → "All systems consistent"
    │  └─ N discrepancies → Detailed report
    ▼
[Alert on Discrepancies]
    │  ┌─ Low severity → Log + email report
    │  └─ High severity → Alert the Ops immediately (Slack/Pager)
    ▼
[Auto-Heal (if configured)]
    │  ┌─ Known fix pattern → Execute auto-repair
    │  └─ Unknown → Flag for human review
    ▼
[Store Report]
    │  └─ Save to S3/DB for audit trail
```

**n8n Nodes:** Schedule Trigger → HTTP Request (x4) → Code (comparison) → Switch → Slack → Set → S3

---

## Implementation Notes

### GDPR Compliance for n8n
- ✅ Self-hosted in eu-central-1 (Frankfurt or Hetzner Germany)
- ✅ No data leaves EU — all API calls to the EU endpoints
- ✅ Audit logging on every workflow execution
- ✅ Configurable data retention for execution logs
- ✅ Secrets stored in AWS Secrets Manager, not in n8n directly

### Where Groovy Would Be (and What We Use Instead)
| SAP CPI Groovy Use | n8n Replacement |
|-------------------|-----------------|
| XML/JSON transformation | n8n Code node (JS/Python) + Set node |
| Field mapping | n8n Mapping UI + Function node |
| Custom validation | n8n Code node + IF node |
| Date/format conversion | n8n Date & Time node |
| API orchestration | n8n HTTP Request + sequence nodes |

### API Dependencies (Need the to Confirm)
| API | Needed For | Owner |
|-----|-----------|-------|
| Vodafone IoT API (REST) | WF#4 — SIM lifecycle | Joerg/Hido |
| Order Management API | WF#1 — Order ingestion | the |
| Outlet/Dealer Management API | WF#2 — Outlet changes | the |
| Product Data Management API | WF#3 — Product changes | the |
| CRM API | WF#5 — Data consistency | the |
| SAP/Odoo ERP API | WF#1, WF#3 — Order + product sync | the |