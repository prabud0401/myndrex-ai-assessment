# Architecture

_Fill in while building. Suggested sections:_

## 1. Problem and scope
## 2. Components (diagram)
```mermaid
flowchart LR
  U[User / Approver] --> UI[Web UI]
  UI --> API[FastAPI backend]
  API --> DB[(PostgreSQL)]
  API --> AG[AI agent + tools]
  AG --> RET[Retrieval over documents - citations]
  AG --> APQ[Approval queue]
  APQ --> AUD[Audit trail]
```
## 3. Data model
## 4. Agent flow, citations, approval gate, refusal when rule is silent
## 5. Security and data handling
## 6. Tests and evaluations
## 7. Decisions and trade-offs
## 8. Limitations and next steps
