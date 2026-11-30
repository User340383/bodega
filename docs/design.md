# Design document

**Owner:** Luis Heyaime, with contributions from José Javier Otazu (capture and AI ingestion), Diushen Cabrera (analysis and guidance) and Gabriel Marte (data and state).
**Baseline:** Milestone 3, *Formal Analysis and Design*, version 1.0 (October 23, 2026), updated to the final system.

This document describes how Bodega is built. Requirements are in [requirements/SRS.md](requirements/SRS.md) and [TRACEABILITY.md](TRACEABILITY.md). Deployment and CI/CD are in [deployment.md](deployment.md). The reasoning behind every change since Milestone 3 is in [INTEGRATION_DECISIONS.md](INTEGRATION_DECISIONS.md), cited as D-nn.

Every diagram below is generated from a Mermaid source in [`architecture/`](architecture/). CI renders each source and checks that the copies here are identical (`scripts/sync_diagrams.py --check`). To change a diagram, edit the `.mmd` file and run `python scripts/sync_diagrams.py`.

## 1. Architecture overview

Bodega is a three-tier web application for one business owner:

- **React single-page app.** Served by nginx from its own container.
- **FastAPI backend.** Owns every rule: validation, privacy masking, AI calls, analysis and persistence.
- **PostgreSQL database.**

Photos go to a private S3-compatible bucket (Cloudflare R2 in production, MinIO locally). Claude reads photos and text and writes the restocking wording. The analysis numbers are always computed by Bodega itself, never by the AI.

<!-- mermaid-source: architecture/01-container.mmd -->
```mermaid
flowchart LR
  USER["Business Owner<br/>(phone or desktop browser)"]
  subgraph SYSTEM["AI Forecasting and Organizational Tool"]
    FRONTEND["React SPA container<br/>React 19 + Vite 8 + Tailwind CSS 4<br/>served by nginx"]
    BACKEND["FastAPI backend container<br/>Python 3.12, FastAPI, pandas, Pillow<br/>validation, privacy, AI calls,<br/>analysis, persistence"]
    DATABASE[("PostgreSQL 16<br/>owners, submissions,<br/>sales records, baselines")]
  end
  STORAGE[("Private object storage<br/>Cloudflare R2 bucket<br/>sanitized images only")]
  AI["Anthropic Claude API<br/>extraction + guidance wording"]
  USER -->|"HTTPS"| FRONTEND
  FRONTEND -->|"HTTPS / REST JSON<br/>Bearer access code"| BACKEND
  BACKEND -->|"SQL over TLS<br/>SQLAlchemy"| DATABASE
  BACKEND -->|"HTTPS / S3 API<br/>put, delete, signed URL"| STORAGE
  BACKEND -->|"HTTPS / REST<br/>Messages API"| AI
  FRONTEND -. "HTTPS GET signed URL<br/>(image preview, 300 s)" .-> STORAGE
```mermaid
```

<!-- mermaid-source: architecture/02b-class-analysis.mmd -->
```mermaid
classDiagram
  direction TB
  class AnalysisController {
    -analyzer: BaselineAnalyzer
    -guidance: GuidanceEngine
    +getAnalysis(ownerId: UUID, asOf: date) AnalysisResult
    +requestGuidance(ownerId: UUID, asOf: date) GuidanceResult
  }
  class BaselineAnalyzer {
    -repository: RecordRepository
    +historyDays: int = 28
    +windowDays: int = 7
    +minLoggedDays: int = 7
    +coverDays: int = 7
    +trendThreshold: float = 0.10
    +computeBaselines(ownerId: UUID, asOf: date) AnalysisResult
    -buildDailyMatrix(records: list~StructuredSalesRecord~) DataFrame
    -averageOf(matrix: DataFrame, days: int, offset: int) Series
    -trend(recentAvg: Decimal, priorAvg: Optional~Decimal~) TrendDirection
    -suggestedQty(avg: Decimal) int
  }
  class GuidanceEngine {
    -llm: LLMService
    +timeoutSeconds: int = 15
    +maxItems: int = 20
    +generateGuidance(estimates: list~BaselineEstimate~) GuidanceResult
    -buildPrompt(estimates: list~BaselineEstimate~) str
    -checkGrounding(raw: str, estimates: list~BaselineEstimate~) GroundingOutcome
    -fallbackTemplate(estimates: list~BaselineEstimate~) list~GuidanceItem~
  }
  class LLMService {
    <<interface>>
    +generateJson(prompt: str, schema: dict, timeout: int) str
  }
  class ClaudeLLMService {

    -client: Anthropic
    -modelName: str
    +generateJson(prompt: str, schema: dict, timeout: int) str
  }
  class MockLLMService {
    -cannedText: str
    -failMode: Optional~str~
    +generateJson(prompt: str, schema: dict, timeout: int) str
  }
  class RecordRepository {
    +getConfirmedRecords(ownerId: UUID, start: date, end: date) list~StructuredSalesRecord~
    +replaceBaselines(ownerId: UUID, asOfDate: date, estimates: list~BaselineEstimate~) None
    +deleteBaselines(ownerId: UUID) None
  }
  class StructuredSalesRecord {
    +itemName: str
    +itemKey: str
    +quantity: Decimal
    +unitPrice: Decimal
    +saleDate: date
  }
  class AnalysisResult {
    +asOf: date
    +loggedDays: int
    +requiredDays: int = 7
    +status: AnalysisStatus
    +estimates: list~BaselineEstimate~
  }
  class BaselineEstimate {
    +id: UUID
    +ownerId: UUID
    +asOfDate: date
    +itemKey: str
    +itemName: str
    +windowDays: int
    +loggedDays: int
    +averageDailyQuantity: Decimal
    +priorAverageDailyQuantity: Optional~Decimal~
    +trend: TrendDirection
    +coverDays: int
    +suggestedRestockQty: int
    +computedAt: datetime
  }
  class GuidanceResult {
    +items: list~GuidanceItem~
    +source: GuidanceSource
    +groundingPassed: bool
    +failedRule: Optional~int~
    +stockNotice: str
  }
  class GuidanceItem {
    +itemName: str
    +suggestedQty: int
    +message: str
  }
  class TrendDirection {
    <<enumeration>>
    UP
    DOWN
    STABLE
    INSUFFICIENT_DATA
  }
  class AnalysisStatus {
    <<enumeration>>
    READY
    INSUFFICIENT_HISTORY
  }
  class GuidanceSource {
    <<enumeration>>
    AI_WORDED
    TEMPLATE
  }
  AnalysisController --> BaselineAnalyzer : keeps
  AnalysisController --> GuidanceEngine : keeps
  BaselineAnalyzer --> RecordRepository : keeps
  BaselineAnalyzer ..> StructuredSalesRecord : reads
  BaselineAnalyzer ..> AnalysisResult : creates
  AnalysisResult *-- "0..*" BaselineEstimate : owns
  GuidanceEngine --> LLMService : keeps
  GuidanceEngine ..> BaselineEstimate : reads

  GuidanceEngine ..> GuidanceResult : creates
  GuidanceResult *-- "0..20" GuidanceItem : owns
  LLMService <|.. ClaudeLLMService : implements
  LLMService <|.. MockLLMService : implements
  BaselineEstimate --> TrendDirection : trend
  AnalysisResult --> AnalysisStatus : status
  GuidanceResult --> GuidanceSource : source
```mermaid
```

**SD-02: extraction fallback when the AI fails.**

<!-- mermaid-source: architecture/03-sd02-extraction-fallback.mmd -->
```mermaid
sequenceDiagram
  autonumber
  actor BusinessOwner
  participant ReactSPA
  participant SalesCaptureController
  participant InferenceService
  participant RecordRepository
  participant VisionModel
  BusinessOwner->>ReactSPA: Submit photo of sales log and sale date
  ReactSPA->>SalesCaptureController: POST /api/v1/extract (file, saleDate)
  Note over SalesCaptureController,RecordRepository: Validation, sanitizeImage, putObject and createSubmission (UPLOADED) exactly as SD-01 steps 4 to 10
  SalesCaptureController->>InferenceService: extractFromImage(submissionId, sanitizedImage)
  InferenceService->>RecordRepository: updateStatus(submissionId, CLASSIFYING)
  InferenceService->>VisionModel: extractFromImage(image, prompt, timeout=30)
  Note right of VisionModel: No valid response within 30 s
  VisionModel-->>InferenceService: ProviderTimeoutError (attempt 1 of 2)
  InferenceService->>InferenceService: wait 1 s
  InferenceService->>VisionModel: extractFromImage(image, prompt, timeout=30) attempt 2
  alt Attempt 2 succeeds
    VisionModel-->>InferenceService: ExtractionResult
    Note over InferenceService,RecordRepository: maskContacts, applyConfidenceBands and saveDraft (NEEDS_VERIFICATION or REJECTED) as SD-01 steps 15 to 17
    InferenceService-->>SalesCaptureController: SalesDraft
    SalesCaptureController-->>ReactSPA: 200 OK ExtractResponse

    ReactSPA-->>BusinessOwner: Draft review continues as in SD-01
  else Attempt 2 also fails
    VisionModel-->>InferenceService: ProviderTimeoutError (attempt 2 of 2)
    InferenceService->>RecordRepository: saveDraft(draft with status AI_UNAVAILABLE, no lines)
    InferenceService-->>SalesCaptureController: SalesDraft (status AI_UNAVAILABLE)
    SalesCaptureController-->>ReactSPA: 200 OK ExtractResponse (status AI_UNAVAILABLE, manualEntry true, imageUrl)
    ReactSPA-->>BusinessOwner: "We could not read this right now" and empty form beside the photo
    BusinessOwner->>ReactSPA: Type item names, quantities and unit prices
    ReactSPA->>SalesCaptureController: POST /api/v1/confirm (submissionId, lines without draftLineId)
    SalesCaptureController->>SalesCaptureController: validateLines(lines)
    SalesCaptureController->>RecordRepository: confirmSubmission(ownerId, submissionId, lines)
    RecordRepository->>RecordRepository: Insert rows with source MANUAL, set CONFIRMED, commit
    RecordRepository-->>SalesCaptureController: ConfirmOutcome (recordIds)
    SalesCaptureController-->>ReactSPA: 201 Created (recordIds)
    ReactSPA-->>BusinessOwner: "Sales saved"
  end
```mermaid
```

**SD-04: text capture and manual entry.**

<!-- mermaid-source: architecture/03-sd04-text-and-manual-entry.mmd -->
```mermaid
sequenceDiagram
  autonumber
  actor BusinessOwner
  participant ReactSPA
  participant SalesCaptureController
  participant InferenceService

  participant RecordRepository
  participant VisionModel
  alt Typed or pasted sales text
    BusinessOwner->>ReactSPA: Paste sales text and choose sale date
    ReactSPA->>SalesCaptureController: POST /api/v1/extract (text, saleDate)
    SalesCaptureController->>SalesCaptureController: validateInput(saleDate, None, text)
    SalesCaptureController->>InferenceService: maskText(text)
    InferenceService-->>SalesCaptureController: maskedText (phones and emails replaced)
    SalesCaptureController->>RecordRepository: createSubmission(ownerId, TEXT, saleDate, None, maskedText)
    RecordRepository-->>SalesCaptureController: submissionId (UPLOADED)
    SalesCaptureController->>InferenceService: extractFromText(submissionId, maskedText)
    InferenceService->>RecordRepository: updateStatus(submissionId, CLASSIFYING)
    InferenceService->>VisionModel: extractFromText(maskedText, prompt, timeout=30)
    VisionModel-->>InferenceService: ExtractionResult
    Note over InferenceService,RecordRepository: maskContacts, applyConfidenceBands, saveDraft. Retry and AI_UNAVAILABLE exactly as SD-02
    InferenceService-->>SalesCaptureController: SalesDraft
    SalesCaptureController-->>ReactSPA: 200 OK ExtractResponse
    ReactSPA-->>BusinessOwner: Draft review and confirm exactly as SD-01 steps 20 to 28
  else Standalone manual entry (no AI)
    BusinessOwner->>ReactSPA: Open "Enter manually", choose date, type lines
    ReactSPA->>ReactSPA: Generate submissionId (UUID v4) once per form
    ReactSPA->>SalesCaptureController: POST /api/v1/manual-entries (submissionId, saleDate, lines)
    SalesCaptureController->>SalesCaptureController: validateInput(saleDate, None, None) and validateLines(lines)
    SalesCaptureController->>RecordRepository: createManualSubmission(ownerId, submissionId, saleDate, lines)
    RecordRepository->>RecordRepository: Insert SUBMISSIONS (MANUAL, CONFIRMED) and SALES_RECORDS (MANUAL) in one transaction
    RecordRepository-->>SalesCaptureController: ConfirmOutcome (recordIds, created)
    SalesCaptureController-->>ReactSPA: 201 Created, or 200 OK when submissionId already exists
    ReactSPA-->>BusinessOwner: "Sales saved"
  end
```mermaid
```

## 6. Data model

PostgreSQL 16, created only by Alembic revisions 001 to 008, which apply the reviewed SQL in `backend/migrations/`. Field limits are enforced in the API, the UI and the database (D-03). Sale dates live on the submission, not on each record (D-11). `IMAGE_DELETION_JOBS` is the outbox that deletes bucket objects after a database commit, so a storage outage never blocks a delete (D-13). Column details are in [DATA_DICTIONARY.md](DATA_DICTIONARY.md).

<!-- mermaid-source: architecture/05-erd.mmd -->
```mermaid
erDiagram
  OWNERS ||--o{ SUBMISSIONS : owns
  OWNERS ||--o{ BASELINE_ESTIMATES : receives
  SUBMISSIONS ||--o{ SALES_RECORDS : contains
  OWNERS {
    uuid id PK
    varchar displayName "max 100"
    timestamptz createdAt
  }
  SUBMISSIONS {
    uuid id PK
    uuid ownerId FK "ON DELETE CASCADE"
    varchar inputType "IMAGE, TEXT or MANUAL"

    varchar status "SubmissionStatus, CHECK"
    date saleDate "not in future"
    varchar imageKey "nullable, IMAGE only"
    text maskedText "nullable, TEXT only"
    jsonb draftPayload "nullable, cleared on confirm"
    timestamptz createdAt
    timestamptz updatedAt
    timestamptz confirmedAt "nullable"
  }
  SALES_RECORDS {
    uuid id PK
    uuid submissionId FK "ON DELETE CASCADE"
    int lineNo "1 to 100, UNIQUE with submissionId"
    varchar itemName "1 to 100 chars, trimmed"
    varchar itemKey "generated: lower(btrim(itemName)), indexed"
    numeric quantity "NUMERIC(10,2), above 0"
    numeric unitPrice "NUMERIC(12,2), 0 or more"
    varchar source "AI_EXTRACTED or MANUAL"
  }
  BASELINE_ESTIMATES {
    uuid id PK
    uuid ownerId FK "ON DELETE CASCADE"
    date asOfDate "UNIQUE with ownerId, itemKey"
    varchar itemKey
    varchar itemName "latest spelling"
    int windowDays "7"
    int loggedDays
    numeric averageDailyQuantity "NUMERIC(12,4)"
    numeric priorAverageDailyQuantity "nullable"
    varchar trend "TrendDirection, CHECK"
    int coverDays "7"
    int suggestedRestockQty "0 or more"
    timestamptz computedAt
  }
  IMAGE_DELETION_JOBS {
    text imageKey PK "outbox: bucket object to delete after commit (D-13)"
    timestamptz createdAt
    int attemptCount "retried while storage is down"
    timestamptz lastAttemptAt "nullable"
  }
```mermaid
```

## 8. Deployment

Production runs on Render from the images CI builds. The pipeline, environment, rollback and monitoring are in [deployment.md](deployment.md).

<!-- mermaid-source: architecture/06-deployment.mmd -->
```mermaid
```

## 9. Security and privacy design

- **Transport:** HTTPS only, with HTTP redirected and HSTS on both services (NFR-711).
- **Access:** constant-time code check. After 10 failures in 15 minutes the client gets 429. The limiter reads only the proxy hop Render appends (D-12).
- **Browser:** CORS allows only the frontend's origin. nginx sends `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` and a restrictive `Permissions-Policy`.
- **Privacy before the AI:**
  - Photos are re-encoded from pixels only, which drops EXIF and location data.
  - Phone numbers and emails are masked in text and in AI output (D-20, D-28).
  - Markup in text is rejected (D-14).
- **Storage:** a private bucket, viewed through 300-second signed URLs. Retention is 30 days ([privacy.md](privacy.md)).
- **Secrets:** only in Render and GitHub settings. Gitleaks scans the history and the built bundle on every CI run (NFR-712).

## 10. Changes since Milestone 3

| Area | Final system | Decision |
|---|---|---|
| Migrations and data access | Alembic with SQLAlchemy models; repository keeps hand-written SQL | D-18 |
| Sales records | match the M3 7.1 ERD; `itemKey` generated and indexed | D-11, migration 006 |
| Image deletion | outbox table `IMAGE_DELETION_JOBS`, retried until storage answers | D-13 |
| Errors | one envelope; 400 for every validation error, never 422 | D-05, D-30 |
| Sales history | `{start, end, records, total, hasMore}` with paging | D-08, D-32 |
| Analysis status | `NO_DATA` and `ESTIMATE_ONLY` added to `READY` and `INSUFFICIENT_HISTORY` | D-09 |
| Delete all data | `POST /data/delete-all` added next to per-submission delete | D-22 |
| Retry | no retry endpoint or transition; one in-request retry only | D-29 |
| Rate limit | right-most trusted proxy hop; uvicorn ignores proxy headers | D-12 |
| Frontend stack | React 19, Vite 8, Tailwind CSS 4 | D-17 |
| Deployment | Render image-backed services running the CI-built GHCR images, with a post-deploy smoke test and automatic rollback; `GET /version` added | Milestone 6, deployment.md |

**Team review.** Each member checks the diagrams of their area against the final code:
- José: SD-01, SD-02, SD-04 and the AI pipeline;
- Diushen: 02b and SD-03;
- Gabriel: 02a, the state diagram and the ERD.

The container, deployment, ERD and state diagrams were updated for the final system on 2026-11-30.
