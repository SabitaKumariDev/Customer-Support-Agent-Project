# AcmeCloud Customer Support Agent

AI-powered customer support agent with RAG, tool actions, and human-in-the-loop safety patterns.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         AcmeCloud Support Agent                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────┐    ┌──────────────┐    ┌─────────────┐    ┌─────────────┐  │
│  │   FastAPI   │───▶│  LangGraph   │───▶│    Tools    │───▶│   SQLite    │  │
│  │  Endpoints  │    │   Workflow   │    │  (Mocked)   │    │ Audit Logs  │  │
│  └─────────────┘    └──────────────┘    └─────────────┘    └─────────────┘  │
│        │                   │                   │                             │
│        │                   ▼                   ▼                             │
│        │           ┌──────────────┐    ┌─────────────┐                      │
│        │           │    FAISS     │    │   OpenAI    │                      │
│        │           │  Vector DB   │    │GPT-4o-mini   │                      │
│        │           └──────────────┘    └─────────────┘                      │
│        │                   │                                                 │
│        ▼                   ▼                                                 │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │                         Knowledge Base (8 MD docs)                     │  │
│  │  • Refund Policy       • Cancellation Policy    • Password Reset      │  │
│  │  • Billing Overview    • Troubleshooting        • Compute Services    │  │
│  │  • Storage Services    • Service Status                               │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘

                        LangGraph Workflow
┌─────────────────────────────────────────────────────────────────────────────┐
│                                                                              │
│   ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐ │
│   │ Classify │──▶│ Retrieve │──▶│  Decide  │──▶│  Verify  │──▶│   HITL   │ │
│   │  Intent  │   │    KB    │   │  Action  │   │   OTP    │   │ Approval │ │
│   └──────────┘   └──────────┘   └──────────┘   └──────────┘   └──────────┘ │
│                                                      │              │       │
│                                                      ▼              ▼       │
│                                               ┌──────────┐   ┌──────────┐   │
│                                               │ Execute  │──▶│ Generate │   │
│                                               │  Tools   │   │ Response │   │
│                                               └──────────┘   └──────────┘   │
│                                                                    │        │
│                                                                    ▼        │
│                                                             ┌──────────┐    │
│                                                             │   Log    │    │
│                                                             │  Action  │    │
│                                                             └──────────┘    │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Features

### Core Capabilities
- **RAG-based KB Answering**: FAISS vector search over 8 markdown documents
- **Tool Actions**: Mocked CRM, Billing, Ticketing, and Telemetry systems
- **Human-in-the-Loop (HITL)**: Manager approval required for refunds and cancellations
- **OTP Verification**: Identity verification for sensitive operations
- **Audit Logging**: Complete audit trail for all actions

### Safety Patterns
- ✅ OTP verification for account changes
- ✅ Manager approval for refunds/cancellations
- ✅ No sensitive info leaks
- ✅ KB retrieval before policy answers (no hallucinations)
- ✅ Graceful tool failure recovery with automatic ticket creation

### Access Control
| Role | Permissions |
|------|-------------|
| `end_user` | Chat, request actions |
| `support_agent` | View audit logs, chat |
| `manager` | Approve/reject refunds, cancellations |

## Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+
- OpenAI API key

### Installation

```bash
# Clone the repository
git clone <repo-url>
cd acmecloud-support-agent

# Backend setup
cd backend
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your API key

# Frontend setup (optional)
cd ../frontend
yarn install

# Run the application
# Backend
cd backend
uvicorn server:app --host 0.0.0.0 --port 8001

# Frontend (separate terminal)
cd frontend
yarn start
```

### Environment Variables

```bash
# Required
OPENAI_API_KEY=your-key-here  # Or OPENAI_API_KEY

```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health check |
| `/api/chat` | POST | Send message to agent |
| `/api/approve` | POST | Approve/reject pending action |
| `/api/approvals` | GET | Get pending approvals |
| `/api/audit` | GET | Get audit logs |
| `/api/verify-otp` | POST | Verify OTP code |
| `/api/kb/documents` | GET | List KB documents |

## Demo Curl Commands

### A. Reset Password (Needs OTP)

```bash
# Step 1: Request password reset
curl -X POST "$API_URL/api/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "demo-session-1",
    "user_id": "user_123",
    "role": "end_user",
    "message": "I need to reset my password"
  }'

# Step 2: Verify with OTP (use the code from response)
curl -X POST "$API_URL/api/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "demo-session-1",
    "user_id": "user_123",
    "role": "end_user",
    "message": "My OTP code is 123456"
  }'
```

### B. Cancel Subscription (OTP + HITL)

```bash
# Step 1: Request cancellation
curl -X POST "$API_URL/api/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "demo-session-2",
    "user_id": "user_123",
    "role": "end_user",
    "message": "I want to cancel my subscription"
  }'

# Step 2: Verify OTP
curl -X POST "$API_URL/api/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "demo-session-2",
    "user_id": "user_123",
    "role": "end_user",
    "message": "123456"
  }'

# Step 3: Manager approves (use approval_id from response)
curl -X POST "$API_URL/api/approve" \
  -H "Content-Type: application/json" \
  -d '{
    "approval_id": "<approval-id>",
    "manager_id": "manager_001",
    "approve": true,
    "reason": "Customer retention attempted"
  }'
```

### C. Refund Request (OTP + HITL)

```bash
# Step 1: Request refund
curl -X POST "$API_URL/api/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "demo-session-3",
    "user_id": "user_123",
    "role": "end_user",
    "message": "I want a refund for my last payment"
  }'

# Follow OTP verification and manager approval as above
```

### D. Service Status (Telemetry + KB)

```bash
curl -X POST "$API_URL/api/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "demo-session-4",
    "user_id": "user_123",
    "role": "end_user",
    "message": "Is there an outage? The database seems slow"
  }'
```

### E. Tool Failure → Fallback Ticket

```bash
# The system has a 10% simulated failure rate
# On failure, a ticket is automatically created
# Check audit log to see failure handling:

curl "$API_URL/api/audit?limit=10"
```

## Running Tests

```bash
cd backend
pytest tests/ -v
```

## Project Structure

```
├── backend/
│   ├── server.py          # FastAPI application
│   ├── agent.py           # LangGraph agent workflow
│   ├── database.py        # SQLite models and operations
│   ├── rag.py             # FAISS vector store
│   ├── tools.py           # Mocked external systems
│   ├── kb_docs/           # Knowledge base documents
│   │   ├── refund_policy.md
│   │   ├── cancellation_policy.md
│   │   ├── password_reset.md
│   │   ├── billing_overview.md
│   │   ├── troubleshooting_common.md
│   │   ├── product_compute.md
│   │   ├── product_storage.md
│   │   └── service_status.md
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   └── src/
│       ├── App.js
│       └── components/
├── tests/
│   └── test_agent.py
├── Dockerfile
└── README.md
```