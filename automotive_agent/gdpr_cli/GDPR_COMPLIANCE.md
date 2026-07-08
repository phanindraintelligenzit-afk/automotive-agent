# Automotive Support — GDPR & EU Compliance Checklist

**Last Updated:** July 8, 2026
**Target Jurisdiction:** Germany / EU (GDPR + EU AI Act)
**Data Controller:** Automotive Support GmbH
**Data Processor:** IntelligenzIT

---

## Part 1: Data Mapping — What Data Flows Through the System

| Data Category | Examples | Source | Sensitivity | Retention |
|--------------|----------|--------|-------------|-----------|
| **Customer Identity** | Name, email, address, phone, customer ID | User input + the CRM | 🟡 Personal | 90 days max |
| **Vehicle Data** | VIN, vehicle model, registration, service history | the systems | 🟡 Personal | 90 days max |
| **SIM/Connectivity Data** | SIM ICCID, IMSI, activation status, data usage | Vodafone IoT API | 🟡 Personal | 90 days max |
| **Order Data** | Order number, product, price, delivery status | the Order API | 🟡 Personal | 90 days max |
| **Location Data** | Vehicle location (if accessed via SIM) | Vodafone IoT API | 🔴 Sensitive (Art. 9) | Not stored unless required |
| **Conversation Data** | Chat messages, user intents, agent responses | User input + AI output | 🟡 Personal | 90 days, then anonymized |
| **Payment Data** | Payment details (if applicable) | User input | 🔴 Highly sensitive | NOT stored by AI agent |

---

## Part 2: GDPR Principles — Compliance Checklist

### ✅ Lawfulness, Fairness & Transparency (Art. 5, 12-14)

- [ ] **Privacy notice displayed** at first user interaction: what data is collected, why, how long
- [ ] **Consent obtained** for any optional data processing (e.g., storing conversation history for quality)
- [ ] **Clear AI disclosure** — users must know they're interacting with an AI, not a human
- [ ] **Language choice** — Privacy notice in German (primary) + English

### ✅ Purpose Limitation (Art. 5)

- [ ] Data collected only for: providing Automotive Support support, processing SIM/order requests
- [ ] NOT used for: marketing, profiling, AI training
- [ ] Bedrock config verified: **Anthropic does NOT train on customer data** (confirmed in DPA)

### ✅ Data Minimization (Art. 5)

- [ ] Agent only asks for data it genuinely needs (VIN for SIM, order# for order status)
- [ ] No collection of: precise location, browsing history, device identifiers
- [ ] Audit: `data_accessed` field in state tracks every data category touched

### ✅ Accuracy (Art. 5)

- [ ] User can review & correct their information in chat
- [ ] KB articles sourced from the's official knowledge base (not AI-generated)
- [ ] Agent's confidence score logged — users warned if confidence is low

### ✅ Storage Limitation (Art. 5)

- [ ] **Conversation retention: 90 days max** (configurable via `DATA_RETENTION_DAYS`)
- [ ] Automated deletion script runs daily
- [ ] Anonymized/deleted after retention period — only aggregated stats retained
- [ ] No data cached on client devices (zero client-side storage)

### ✅ Integrity & Confidentiality (Art. 5, 32)

- [ ] **Encryption at rest** (AWS KMS — AES-256)
- [ ] **Encryption in transit** (TLS 1.3)
- [ ] **Access controls** — IAM roles, no hardcoded credentials
- [ ] **Secrets in AWS Secrets Manager** — not in code, not in n8n
- [ ] **Audit logging** for all data access (implemented in agent state)

### ✅ Accountability (Art. 5)

- [ ] **Data Processing Agreement (DPA)** signed between IntelligenzIT and Automotive Support
- [ ] **Record of processing activities** maintained (this document)
- [ ] **Data Protection Officer (DPO)** contact available

---

## Part 3: Data Subject Rights (Art. 15-22)

| Right | Implementation | Endpoint |
|-------|---------------|----------|
| **Right of Access (Art. 15)** | User can request all data held about them | `GET /audit/{session_id}` |
| **Right to Rectification (Art. 16)** | User can correct data via chat or form | In-chat correction flow |
| **Right to Erasure (Art. 17)** | User can request deletion | `POST /delete/{session_id}` |
| **Right to Restrict Processing (Art. 18)** | User can opt out of processing | Chat: "I want to restrict processing" |
| **Right to Data Portability (Art. 20)** | Export conversation data in JSON/CSV | `GET /export/{session_id}` |
| **Right to Object (Art. 21)** | User can object to automated processing | Escalated to human |
| **Right to Human Intervention (Art. 22)** | User can request a human at any time | "Talk to a human" → escalation agent |
| **Right to Explanation** | Decision trace for every AI action | `GET /audit/{session_id}` shows intent, routing, KB sources |

---

## Part 4: EU AI Act Compliance

As an AI system deployed in the EU, this chatbot falls under the **EU AI Act (2025)** — likely **Limited Risk** category (transparency obligations).

- [ ] **AI disclosure** — Users informed they're interacting with AI (not deception)
- [ ] **Transparency** — Clear capability/limitation disclosure
- [ ] **Human oversight** — Escalation path always available
- [ ] **Accuracy & robustness** — Confidence thresholds, fallback to human
- [ ] **Documentation** — Technical documentation maintained (this repo)

**Not High Risk** — The system does NOT:
- Make binding decisions about users (no credit, employment, legal decisions)
- Use biometric categorization
- Operate as a safety-critical component

---

## Part 5: Infrastructure Compliance

### AWS eu-central-1 (Frankfurt) — All Services

| Service | GDPR Ready | Notes |
|---------|-----------|-------|
| Bedrock (Claude Sonnet) | ✅ | Anthropic DPA via AWS. Data NOT used for training. |
| Bedrock Knowledge Bases | ✅ | Data stored in eu-central-1 S3, encrypted. |
| ECS Fargate | ✅ | Serverless. No persistent infra. |
| RDS PostgreSQL | ✅ | Encryption at rest. Automated backups. |
| ElastiCache Redis | ✅ | In-memory only. No persistence needed. |
| Secrets Manager | ✅ | KMS encrypted. |
| CloudWatch Logs | ⚠️ | Configure log retention (90 days, not indefinite). |

### n8n Self-Hosted in EU

- [ ] n8n deployed on ECS (eu-central-1) OR Hetzner Germany VPS
- [ ] n8n Cloud NOT used (data would go to US-based n8n servers)
- [ ] Execution log retention configured (90 days)
- [ ] Secrets not stored in n8n — use the's AWS Secrets Manager via HTTP node
- [ ] n8n database (PostgreSQL/SQLite) in EU region

---

## Part 6: Operational Procedures

### Data Breach Notification (Art. 33-34)

1. Detect → Alert Automotive Support IT security
2. Contain → Isolate affected systems
3. Assess → Determine scope, data types affected
4. Notify → the notifies DPA within 72 hours
5. Communicate → the notifies affected data subjects

### Subject Access Request (SAR) Procedure

1. User requests access to their data (via chat or email)
2. IntelligenzIT verifies identity (via the)
3. Export data from RDS + audit logs
4. Deliver to user within 30 days (GDPR requirement)
5. Document the request + response

### Data Deletion Procedure

1. Cron job runs daily: deletes conversations older than `DATA_RETENTION_DAYS`
2. Hard delete from RDS (not soft-delete — GDPR erasure)
3. Retain only anonymized aggregate metrics (counts, no PII)
4. Document in deletion log

---

## Part 7: Implementation Status

| Item | Status | Owner | Deadline |
|------|--------|-------|----------|
| DPA between IntelligenzIT + the | ❌ Not started | the Legal | Before go-live |
| Bedrock data residency verification | ✅ Confirmed (eu-central-1) | — | Done |
| n8n self-hosted in EU | ⚠️ Design phase | Maheswar | Week 3 |
| Audit logging (agent state) | ✅ Implemented | Me | Done |
| Privacy notice text | ❌ Not drafted | the Legal | Week 5 |
| Data retention cron | ❌ Not implemented | Maheswar | Week 4 |
| User data export endpoint | ⚠️ Stub in place | Me | Week 6 |
| User data deletion endpoint | ❌ Not implemented | Siva | Week 6 |
| DPIA (Data Protection Impact Assessment) | ❌ the's responsibility | Automotive Support | Before go-live |