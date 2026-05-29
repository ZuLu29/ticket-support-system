# Design Document: AI-Assisted Support Ticket System

## Overview

The AI-Assisted Support Ticket System is a full-stack web application built on Django (backend), React (frontend), and PostgreSQL (database). When a user submits a support ticket, the system asynchronously invokes an AI service (OpenAI or Gemini) to categorize the ticket, assign a priority, and draft a suggested reply. Support agents review tickets alongside AI suggestions and submit final responses. The system enforces a defined ticket lifecycle, delivers email notifications via SendGrid, pushes real-time updates over WebSockets (Django Channels), and exposes an analytics dashboard for admins.

The architecture follows a clean separation between the REST API layer, background task processing, real-time messaging, and the React SPA. All AI analysis and email delivery happen asynchronously via Celery workers to avoid blocking HTTP responses.

---

## Architecture

```mermaid
graph TD
    subgraph Client
        A[React SPA]
    end

    subgraph Django Backend
        B[Django REST Framework API]
        C[Celery Worker]
        D[Django Channels / WebSocket Server]
        E[Channel Layer - Redis]
    end

    subgraph External Services
        F[OpenAI / Gemini API]
        G[SendGrid API]
    end

    subgraph Data
        H[(PostgreSQL)]
        I[(Redis - Celery Broker + Channel Layer)]
    end

    A -- HTTP REST --> B
    A -- WebSocket --> D
    B -- Enqueue Task --> I
    C -- Dequeue Task --> I
    C -- AI Analysis --> F
    C -- Send Email --> G
    C -- DB Read/Write --> H
    B -- DB Read/Write --> H
    D -- Pub/Sub --> E
    C -- Publish Event --> E
```

**Key architectural decisions:**

- **Celery + Redis** handles all async work: AI analysis, email delivery, and WebSocket event publishing. This keeps HTTP response times fast and decouples side effects from the request cycle.
- **Django Channels** with a Redis channel layer provides WebSocket support. Celery workers publish events to Redis channels; Channels consumers deliver them to connected clients.
- **Django REST Framework (DRF)** exposes the REST API with JWT authentication (via `djangorestframework-simplejwt`).
- **React SPA** communicates with the backend via REST for data operations and WebSocket for real-time updates.

---

## Components and Interfaces

### Backend Components

#### 1. Authentication Service
- Handles user registration, login, and JWT token issuance/refresh.
- Enforces role-based access control (User, Agent, Admin) via DRF permission classes.
- Endpoints:
  - `POST /api/auth/register/` — register a new user (role: User by default)
  - `POST /api/auth/login/` — obtain JWT access + refresh tokens
  - `POST /api/auth/token/refresh/` — refresh access token

#### 2. Ticket API
- CRUD operations for tickets, scoped by role.
- Endpoints:
  - `POST /api/tickets/` — create ticket (User)
  - `GET /api/tickets/` — list tickets (User: own only; Agent/Admin: all)
  - `GET /api/tickets/{id}/` — retrieve ticket detail
  - `PATCH /api/tickets/{id}/status/` — update ticket status (Agent/Admin)
  - `POST /api/tickets/{id}/response/` — submit agent response (Agent/Admin)

#### 3. AI Analysis Task (Celery)
- Triggered after ticket creation.
- Calls OpenAI or Gemini API with a structured prompt.
- Persists the `AIsuggestion` record.
- Publishes a WebSocket event on completion.
- Falls back gracefully on API failure (logs error, ticket remains accessible).

#### 4. Notification Task (Celery)
- Triggered on ticket status changes and ticket creation.
- Sends transactional emails via SendGrid.
- Logs delivery failures without blocking status persistence.

#### 5. WebSocket Consumer (Django Channels)
- Handles WebSocket connections from authenticated clients.
- Routes clients to appropriate channel groups:
  - `agents_admins` — receives all ticket events
  - `ticket_{id}` — receives events for a specific ticket (used by Users viewing their own ticket)
- Sends current ticket state on reconnection.

#### 6. Analytics API
- Admin-only endpoint.
- Endpoint: `GET /api/analytics/` — accepts optional `start_date` and `end_date` query params.
- Returns aggregated metrics: counts by category/status/priority, average resolution time, daily ticket counts (last 30 days), AI acceptance rate.

### Frontend Components

#### 1. Auth Pages
- Login, Register forms.
- JWT token storage in `httpOnly` cookies or `localStorage` (with CSRF protection).

#### 2. Ticket Submission Form
- Subject (max 255 chars) + Description (max 5000 chars) with client-side validation.
- Displays returned ticket ID on success.

#### 3. Ticket List View
- Users see their own tickets; Agents/Admins see all.
- Real-time updates via WebSocket (new tickets appear without refresh).

#### 4. Ticket Detail View
- Displays subject, description, status, category, priority, AI suggestion.
- Agent controls: accept / edit / override AI suggestion, update category/priority, submit response.
- Real-time AI suggestion display (pushed via WebSocket when analysis completes).

#### 5. Analytics Dashboard (Admin only)
- Charts for tickets by category, status, priority.
- Average resolution time.
- Daily ticket volume (30-day sparkline).
- Date range filter.
- AI acceptance rate.

---

## Data Models

### User (extends Django AbstractUser)

| Field       | Type         | Notes                              |
|-------------|--------------|-------------------------------------|
| id          | UUID (PK)    | Auto-generated                      |
| email       | EmailField   | Unique, used as username            |
| role        | CharField    | Choices: `user`, `agent`, `admin`   |
| created_at  | DateTimeField| Auto-set on creation                |

### Ticket

| Field            | Type          | Notes                                      |
|------------------|---------------|--------------------------------------------|
| id               | UUID (PK)     | Auto-generated                             |
| user             | FK → User     | Submitting user                            |
| subject          | CharField(255)| Required                                   |
| description      | TextField     | Required, max 5000 chars (validated)       |
| status           | CharField     | Choices: `open`, `in_progress`, `resolved` |
| category         | CharField     | Choices: `bug`, `billing`, `technical`, `general`; nullable |
| priority         | CharField     | Choices: `low`, `medium`, `high`, `urgent`; nullable |
| created_at       | DateTimeField | Auto-set on creation                       |
| resolved_at      | DateTimeField | Nullable; set when status → `resolved`     |
| status_updated_at| DateTimeField | Updated on every status change             |

### AIsuggestion

| Field           | Type          | Notes                                      |
|-----------------|---------------|--------------------------------------------|
| id              | UUID (PK)     | Auto-generated                             |
| ticket          | OneToOne → Ticket | One suggestion per ticket              |
| category        | CharField     | AI-assigned category                       |
| priority        | CharField     | AI-assigned priority                       |
| reply_text      | TextField     | Max 2000 chars                             |
| created_at      | DateTimeField | Auto-set                                   |

### AgentResponse

| Field           | Type          | Notes                                                        |
|-----------------|---------------|--------------------------------------------------------------|
| id              | UUID (PK)     | Auto-generated                                               |
| ticket          | OneToOne → Ticket | One response per ticket                                  |
| agent           | FK → User     | Responding agent                                             |
| response_text   | TextField     | Final reply text                                             |
| action          | CharField     | Choices: `accepted`, `edited`, `overridden`                  |
| category        | CharField     | Final category (may differ from AI suggestion)               |
| priority        | CharField     | Final priority (may differ from AI suggestion)               |
| created_at      | DateTimeField | Auto-set                                                     |

### TicketStatusHistory

| Field       | Type          | Notes                              |
|-------------|---------------|------------------------------------|
| id          | UUID (PK)     | Auto-generated                     |
| ticket      | FK → Ticket   | Related ticket                     |
| old_status  | CharField     | Previous status                    |
| new_status  | CharField     | New status                         |
| changed_at  | DateTimeField | Auto-set                           |
| changed_by  | FK → User     | Agent/Admin who made the change    |

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

**Property reflection notes:**
- 1.1 and 1.2 are both length-bounded non-empty validation rules — combined into one property covering both fields.
- 2.1 and 2.5 overlap (2.5 is subsumed by 2.1 — if the suggestion is created with all fields, it is necessarily linked to the ticket).
- 4.1 and 4.2 are two sides of the same state machine invariant — combined into one property.
- 7.1, 7.2, and 7.3 are all grouping-count aggregations — combined into one property covering all three dimensions.
- 5.1 and 5.2 are both notification-dispatch properties — combined into one property covering all status-triggered notifications.

---

### Property 1: Ticket field validation enforces length and non-empty constraints

*For any* string submitted as a ticket subject or description, the validator SHALL accept the input if and only if it is non-empty and within the allowed length limit (subject ≤ 255 chars, description ≤ 5000 chars), and SHALL reject it otherwise without persisting a ticket.

**Validates: Requirements 1.1, 1.2, 1.4**

---

### Property 2: Ticket creation round-trip

*For any* valid (subject, description) pair, creating a ticket SHALL persist a record with `status = open`, a non-null `created_at` timestamp, and return the persisted ticket's unique identifier in the response.

**Validates: Requirements 1.3, 1.5**

---

### Property 3: AI suggestion is created for every successfully persisted ticket

*For any* valid ticket (with mocked AI API), triggering AI analysis SHALL produce an `AIsuggestion` record linked to that ticket, with `category` in `{bug, billing, technical, general}`, `priority` in `{low, medium, high, urgent}`, and `reply_text` of at most 2000 characters.

**Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5**

---

### Property 4: AI failure leaves ticket accessible without suggestion

*For any* ticket where the AI API call fails (exception, timeout, or invalid response), the ticket SHALL remain persisted in the database, no `AIsuggestion` record SHALL exist for that ticket, and the error SHALL be logged.

**Validates: Requirements 2.6**

---

### Property 5: Ticket detail response contains all required fields

*For any* ticket (with or without an AI suggestion), the ticket detail API response SHALL contain subject, description, status, category, priority, and the AI suggestion object (or null if absent).

**Validates: Requirements 3.1**

---

### Property 6: Agent response persists with correct action classification and overrides

*For any* agent response submission with a given action (`accepted`, `edited`, or `overridden`) and any valid (category, priority) pair, the persisted `AgentResponse` SHALL record the submitted action, category, priority, and response text exactly as submitted.

**Validates: Requirements 3.5, 3.6**

---

### Property 7: Submitting an agent response transitions Open ticket to In Progress

*For any* ticket with `status = open`, submitting an agent response SHALL update the ticket status to `in_progress`.

**Validates: Requirements 3.7**

---

### Property 8: Status transition state machine invariant

*For any* ticket in any status, only the allowed transitions (`open → in_progress`, `in_progress → resolved`, and admin-only `resolved → open`) SHALL succeed; all other transition attempts SHALL return an error and leave the ticket status unchanged.

**Validates: Requirements 4.1, 4.2, 4.4**

---

### Property 9: Resolving a ticket records a resolution timestamp and audit history

*For any* ticket transitioned to `resolved`, the ticket SHALL have a non-null `resolved_at` timestamp, and a `TicketStatusHistory` record SHALL be created capturing the old status, new status, and change timestamp.

**Validates: Requirements 4.3, 4.5**

---

### Property 10: Status change notifications are dispatched for all triggering transitions

*For any* ticket status change to `in_progress` or `resolved` (with mocked SendGrid), the notification task SHALL invoke the SendGrid client with the correct recipient email and relevant ticket data (including agent response text for `resolved` transitions). For any ticket creation, a confirmation email SHALL be dispatched to the submitting user.

**Validates: Requirements 5.1, 5.2, 5.6**

---

### Property 11: Email delivery failure does not prevent status persistence

*For any* ticket status change where the SendGrid call raises an exception, the ticket status change SHALL remain persisted in the database and the failure SHALL be logged with the ticket identifier and recipient address.

**Validates: Requirements 5.4**

---

### Property 12: WebSocket events are published for all ticket mutations

*For any* ticket creation, status change, or AI suggestion persistence (with mocked channel layer), the system SHALL invoke `group_send` on the appropriate channel group (`agents_admins` for creation and status changes; `ticket_{id}` for AI suggestions and user-facing status updates) with the correct event type and ticket data.

**Validates: Requirements 6.1, 6.2, 6.3, 6.4**

---

### Property 13: Analytics aggregations are correct for any ticket dataset

*For any* set of tickets with known category, status, and priority distributions, the analytics endpoint SHALL return counts that exactly match the actual distribution. For any set of resolved tickets with known timestamps, the average resolution time SHALL equal the arithmetic mean of (resolved_at − created_at) in hours. For any date range filter, only tickets with `created_at` within the range SHALL be included in all metrics.

**Validates: Requirements 7.1, 7.2, 7.3, 7.4, 7.5, 7.6**

---

### Property 14: AI acceptance rate is computed correctly

*For any* set of agent responses with a known distribution of `accepted`, `edited`, and `overridden` actions, the analytics endpoint SHALL return an acceptance rate equal to `accepted_count / total_count`.

**Validates: Requirements 7.7**

---

### Property 15: Authentication and authorization boundaries are enforced for all endpoints

*For any* protected endpoint, an unauthenticated request SHALL receive a 401 response. For any endpoint restricted to Agent or Admin roles, a request authenticated as a User SHALL receive a 403 response. For any ticket list query by a User, only that user's own tickets SHALL be returned. For any user registration, the assigned role SHALL be `user`.

**Validates: Requirements 8.2, 8.3, 8.4, 8.7**

---

## Error Handling

### AI Service Failures
- The Celery task wraps the AI API call in a `try/except` block.
- On any exception (network error, timeout, invalid JSON, unexpected response shape), the task logs the error with the ticket ID and exception details, then exits without creating an `AIsuggestion`.
- The ticket remains in `open` status and is fully accessible to agents.
- A retry policy (max 2 retries with exponential backoff) is applied before giving up.

### Email Delivery Failures
- The Celery notification task wraps the SendGrid call in a `try/except` block.
- On failure, the task logs the ticket ID, recipient address, and exception. It does not retry automatically (to avoid duplicate emails), but the failure is recorded for manual follow-up.
- The ticket status change is committed to the database before the notification task is enqueued, so email failure never rolls back a status change.

### Invalid Status Transitions
- The `PATCH /api/tickets/{id}/status/` endpoint validates the requested transition against the allowed state machine before writing to the database.
- Invalid transitions return HTTP 400 with a descriptive error message identifying the current status and the disallowed target.

### WebSocket Disconnections
- Django Channels handles disconnection gracefully; the consumer's `disconnect` handler removes the client from channel groups.
- On reconnection, the `connect` handler fetches and sends the current state of relevant tickets so the client is immediately up to date.

### Input Validation
- DRF serializers enforce all field-level constraints (max length, required fields, valid choices).
- Validation errors return HTTP 400 with a structured JSON body mapping field names to error messages.

### Authentication and Authorization
- JWT tokens are validated on every request via DRF's `IsAuthenticated` permission class.
- Role-based permissions are enforced via custom DRF permission classes (`IsAgent`, `IsAdmin`).
- Expired or invalid tokens return HTTP 401; insufficient role returns HTTP 403.

---

## Testing Strategy

### Dual Testing Approach

This feature uses both **property-based tests** and **example-based unit tests** as complementary layers:

- **Property-based tests** (using [Hypothesis](https://hypothesis.readthedocs.io/)) validate universal correctness properties across a wide range of generated inputs. Each property defined in the Correctness Properties section maps to exactly one property-based test.
- **Unit tests** (using Django's `TestCase` + `pytest`) validate specific examples, edge cases, integration points, and role-based access scenarios.
- **Integration tests** validate timing requirements and end-to-end flows (AI analysis latency, email delivery latency).

### Property-Based Testing Configuration

- Library: **Hypothesis** (Python)
- Minimum iterations: **100 per property** (Hypothesis default `max_examples=100`)
- Each property test is tagged with a comment referencing the design property:
  ```python
  # Feature: ai-support-ticket-system, Property 1: Ticket field validation enforces length and non-empty constraints
  @given(st.text())
  @settings(max_examples=100)
  def test_ticket_field_validation(subject):
      ...
  ```
- Hypothesis strategies used: `st.text()`, `st.integers()`, `st.sampled_from()`, `st.builds()`, `st.lists()`

### Unit Test Coverage

- Ticket creation, retrieval, and validation (all field combinations)
- Agent response submission with each action type (`accepted`, `edited`, `overridden`)
- Status transition: all valid and invalid transitions
- Analytics calculations with known datasets
- Role-based access: User, Agent, Admin for each endpoint
- WebSocket consumer connect/disconnect/receive handlers (using `channels.testing.WebsocketCommunicator`)
- Celery task behavior with mocked AI API and mocked SendGrid

### Integration Tests

- AI analysis latency: verify `AIsuggestion` is created within 30 seconds of ticket creation (real or near-real AI call)
- Email delivery latency: verify notification task completes within 60 seconds
- End-to-end ticket lifecycle: create → AI analysis → agent response → resolve → notifications

### Test Infrastructure

- `pytest-django` for Django test runner integration
- `factory_boy` for test data generation
- `unittest.mock` / `pytest-mock` for mocking external services (AI API, SendGrid, Redis channel layer)
- `channels.testing` for WebSocket consumer tests
- `celery.contrib.pytest` for Celery task testing with `CELERY_TASK_ALWAYS_EAGER=True`
