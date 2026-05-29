# Implementation Plan: AI-Assisted Support Ticket System

## Overview

Implement the AI-Assisted Support Ticket System incrementally, starting with the Django project scaffold and data models, then building the REST API, async AI and email tasks, WebSocket layer, React frontend, and analytics. Each task builds on the previous and ends with the feature wired into the running application.

## Tasks

- [ ] 1. Scaffold Django project and configure dependencies
  - Create Django project with apps: `accounts`, `tickets`, `analytics`
  - Install and configure: `djangorestframework`, `djangorestframework-simplejwt`, `django-channels`, `celery`, `redis`, `psycopg2-binary`, `hypothesis`, `pytest-django`, `factory_boy`, `pytest-mock`, `celery[redis]`, `channels_redis`, `sendgrid`
  - Configure `settings.py`: PostgreSQL database, Redis as Celery broker and Django Channels channel layer, `INSTALLED_APPS`, `CHANNEL_LAYERS`, `CELERY_BROKER_URL`
  - Create `celery.py` app entry point and wire it into `__init__.py`
  - Set up `pytest.ini` / `conftest.py` with `pytest-django` settings and `CELERY_TASK_ALWAYS_EAGER=True` fixture
  - _Requirements: 2.1, 5.1, 6.1_

- [ ] 2. Implement User model and authentication
  - [ ] 2.1 Create custom User model extending `AbstractUser`
    - Add `role` field with choices `user`, `agent`, `admin`; default `user`
    - Use `email` as `USERNAME_FIELD`; set `id` as UUID primary key
    - Create and run initial migration
    - _Requirements: 8.1, 8.7_

  - [ ]* 2.2 Write property test for user registration default role
    - **Property 15: Authentication and authorization boundaries — registration assigns `user` role**
    - **Validates: Requirements 8.7**

  - [ ] 2.3 Implement authentication endpoints
    - `POST /api/auth/register/` — create user, assign `user` role, return JWT tokens
    - `POST /api/auth/login/` — validate credentials, return JWT access + refresh tokens
    - `POST /api/auth/token/refresh/` — refresh access token
    - Use `djangorestframework-simplejwt` for token issuance
    - _Requirements: 8.1, 8.7_

  - [ ] 2.4 Implement role-based DRF permission classes
    - Create `IsAgent` and `IsAdmin` permission classes
    - Apply `IsAuthenticated` globally; apply role permissions per view
    - _Requirements: 8.2, 8.3, 8.5, 8.6_

  - [ ]* 2.5 Write property test for authentication and authorization boundaries
    - **Property 15: Unauthenticated requests return 401; User role on Agent/Admin endpoints returns 403**
    - **Validates: Requirements 8.2, 8.3**

- [ ] 3. Implement Ticket data models and validation
  - [ ] 3.1 Create `Ticket`, `AIsuggestion`, `AgentResponse`, and `TicketStatusHistory` models
    - All primary keys as UUID; define all fields, choices, and FK relationships per data model spec
    - Add `max_length` validators on `description` (5000) and `reply_text` (2000)
    - Create and run migrations
    - _Requirements: 1.1, 1.2, 2.2, 2.3, 2.4, 3.6, 4.3, 4.5_

  - [ ]* 3.2 Write property test for ticket field validation
    - **Property 1: Ticket field validation enforces length and non-empty constraints**
    - **Validates: Requirements 1.1, 1.2, 1.4**

- [ ] 4. Implement Ticket REST API
  - [ ] 4.1 Implement ticket creation endpoint
    - `POST /api/tickets/` — validate subject (≤255, non-empty) and description (≤5000, non-empty) via DRF serializer
    - Persist ticket with `status=open` and `created_at`; return ticket `id` in response
    - Enqueue AI analysis Celery task after successful creation
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

  - [ ]* 4.2 Write property test for ticket creation round-trip
    - **Property 2: Ticket creation round-trip — valid inputs persist with status=open and return id**
    - **Validates: Requirements 1.3, 1.5**

  - [ ] 4.3 Implement ticket list and detail endpoints
    - `GET /api/tickets/` — Users see own tickets only; Agents/Admins see all
    - `GET /api/tickets/{id}/` — return all required fields including nested `AIsuggestion` (or null)
    - _Requirements: 3.1, 8.4, 8.5_

  - [ ]* 4.4 Write property test for ticket detail response completeness and data isolation
    - **Property 5: Ticket detail response contains all required fields**
    - **Property 15: Users only see their own tickets**
    - **Validates: Requirements 3.1, 8.4**

  - [ ] 4.5 Implement ticket status update endpoint
    - `PATCH /api/tickets/{id}/status/` — validate transition against allowed state machine
    - Allowed: `open→in_progress`, `in_progress→resolved`; Admin-only: `resolved→open`
    - On `resolved`, set `resolved_at`; always create `TicketStatusHistory` record
    - Enqueue notification Celery task after successful transition
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5_

  - [ ]* 4.6 Write property test for status transition state machine
    - **Property 8: Status transition state machine invariant**
    - **Validates: Requirements 4.1, 4.2, 4.4**

  - [ ]* 4.7 Write property test for resolution timestamp and audit history
    - **Property 9: Resolving a ticket records a resolution timestamp and audit history**
    - **Validates: Requirements 4.3, 4.5**

  - [ ] 4.8 Implement agent response submission endpoint
    - `POST /api/tickets/{id}/response/` — accept `response_text`, `action`, `category`, `priority`
    - Persist `AgentResponse`; update ticket `status` to `in_progress` if currently `open`
    - Update ticket `category` and `priority` from agent response values
    - _Requirements: 3.2, 3.3, 3.4, 3.5, 3.6, 3.7_

  - [ ]* 4.9 Write property test for agent response persistence and status transition
    - **Property 6: Agent response persists with correct action classification and overrides**
    - **Property 7: Submitting an agent response transitions Open ticket to In Progress**
    - **Validates: Requirements 3.5, 3.6, 3.7**

- [ ] 5. Checkpoint — Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 6. Implement AI analysis Celery task
  - [ ] 6.1 Create `analyze_ticket` Celery task
    - Accept `ticket_id`; fetch ticket from DB
    - Build structured prompt from subject and description
    - Call OpenAI or Gemini API (configurable via `settings.AI_PROVIDER`)
    - Parse response to extract category (map to valid choices), priority (map to valid choices), and reply text (truncate to 2000 chars)
    - Persist `AIsuggestion` linked to ticket
    - On any exception: log error with ticket ID, do not create `AIsuggestion`; apply retry policy (max 2 retries, exponential backoff)
    - Publish WebSocket event after successful persistence
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6_

  - [ ]* 6.2 Write property test for AI suggestion creation
    - **Property 3: AI suggestion is created for every successfully persisted ticket**
    - **Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5**

  - [ ]* 6.3 Write property test for AI failure graceful degradation
    - **Property 4: AI failure leaves ticket accessible without suggestion**
    - **Validates: Requirements 2.6**

- [ ] 7. Implement email notification Celery tasks
  - [ ] 7.1 Create `send_ticket_confirmation` Celery task
    - Accept `ticket_id`; fetch ticket and user from DB
    - Send confirmation email via SendGrid with ticket ID and subject
    - On SendGrid exception: log failure with ticket ID and recipient address; do not retry
    - _Requirements: 5.5, 5.6_

  - [ ] 7.2 Create `send_status_change_notification` Celery task
    - Accept `ticket_id` and `new_status`; fetch ticket, user, and agent response from DB
    - For `in_progress`: send "ticket under review" email to user
    - For `resolved`: send email including `AgentResponse.response_text`
    - On SendGrid exception: log failure; do not retry
    - _Requirements: 5.1, 5.2, 5.4, 5.5_

  - [ ] 7.3 Wire notification tasks into ticket creation and status update endpoints
    - Enqueue `send_ticket_confirmation` after ticket creation
    - Enqueue `send_status_change_notification` after status update
    - _Requirements: 5.1, 5.2, 5.6_

  - [ ]* 7.4 Write property test for notification dispatch
    - **Property 10: Status change notifications are dispatched for all triggering transitions**
    - **Validates: Requirements 5.1, 5.2, 5.6**

  - [ ]* 7.5 Write property test for email failure resilience
    - **Property 11: Email delivery failure does not prevent status persistence**
    - **Validates: Requirements 5.4**

- [ ] 8. Implement WebSocket layer with Django Channels
  - [ ] 8.1 Create `TicketConsumer` Django Channels WebSocket consumer
    - On `connect`: authenticate user from JWT in query string or cookie; add to `agents_admins` group (if agent/admin) and `ticket_{id}` group for each of the user's tickets; send current ticket state
    - On `disconnect`: remove from all channel groups
    - Handle `ticket.update`, `ticket.created`, `ai.suggestion` event types and forward to WebSocket
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_

  - [ ] 8.2 Add WebSocket event publishing to Celery tasks and API views
    - After ticket creation: `group_send` to `agents_admins` with `ticket.created` event
    - After status change: `group_send` to `agents_admins` and `ticket_{id}` with `ticket.update` event
    - After AI suggestion persistence: `group_send` to `ticket_{id}` with `ai.suggestion` event
    - _Requirements: 6.1, 6.2, 6.3, 6.4_

  - [ ]* 8.3 Write property test for WebSocket event publishing
    - **Property 12: WebSocket events are published for all ticket mutations**
    - **Validates: Requirements 6.1, 6.2, 6.3, 6.4**

- [ ] 9. Implement Analytics API
  - [ ] 9.1 Create analytics aggregation queries
    - Count tickets grouped by category, status, priority
    - Compute average resolution time (mean of `resolved_at - created_at` in hours for resolved tickets)
    - Count tickets created per day for last 30 days
    - Compute AI acceptance rate (`accepted` count / total `AgentResponse` count)
    - All queries accept optional `start_date` / `end_date` filter parameters
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7_

  - [ ] 9.2 Expose `GET /api/analytics/` endpoint (Admin only)
    - Accept `start_date` and `end_date` query params (ISO 8601)
    - Return all aggregated metrics as JSON
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 8.6_

  - [ ]* 9.3 Write property test for analytics aggregation correctness
    - **Property 13: Analytics aggregations are correct for any ticket dataset**
    - **Validates: Requirements 7.1, 7.2, 7.3, 7.4, 7.5, 7.6**

  - [ ]* 9.4 Write property test for AI acceptance rate calculation
    - **Property 14: AI acceptance rate is computed correctly**
    - **Validates: Requirements 7.7**

- [ ] 10. Checkpoint — Ensure all backend tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 11. Implement React frontend — project setup and auth
  - [ ] 11.1 Create React app with routing and API client
    - Set up React project (Vite + TypeScript recommended)
    - Install: `axios`, `react-router-dom`, `react-query` (or SWR), a WebSocket client library
    - Create `apiClient.ts` with JWT token injection via Axios interceptors
    - Create `AuthContext` for storing and refreshing JWT tokens
    - _Requirements: 8.1, 8.2_

  - [ ] 11.2 Implement Login and Register pages
    - Login form: email + password → `POST /api/auth/login/` → store tokens
    - Register form: email + password → `POST /api/auth/register/`
    - Redirect to ticket list on success; show validation errors on failure
    - _Requirements: 8.1, 8.7_

- [ ] 12. Implement React frontend — ticket submission and list
  - [ ] 12.1 Implement Ticket Submission Form
    - Subject field (max 255 chars) + Description textarea (max 5000 chars) with client-side validation
    - On success: display returned ticket ID; clear form
    - On validation error: display field-level error messages
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

  - [ ] 12.2 Implement Ticket List View
    - Fetch tickets from `GET /api/tickets/`; display subject, status, priority, created date
    - Users see own tickets; Agents/Admins see all (backend-enforced)
    - Subscribe to WebSocket `ticket.created` events; prepend new tickets to list without page refresh
    - _Requirements: 6.1, 8.4, 8.5_

- [ ] 13. Implement React frontend — ticket detail and agent response
  - [ ] 13.1 Implement Ticket Detail View
    - Display subject, description, status, category, priority
    - Show AI suggestion panel (category, priority, reply text) when present; show loading state while AI analysis is pending
    - Subscribe to WebSocket `ai.suggestion` and `ticket.update` events for this ticket
    - _Requirements: 3.1, 6.2, 6.3, 6.4_

  - [ ] 13.2 Implement Agent Response Panel (Agent/Admin only)
    - "Accept" button: pre-fills response text with AI suggestion, sets action to `accepted`
    - "Edit" button: pre-fills response text for editing, sets action to `edited`
    - "Override" button: clears response text for original composition, sets action to `overridden`
    - Category and Priority dropdowns (pre-filled from AI suggestion, editable)
    - Submit button: `POST /api/tickets/{id}/response/`
    - _Requirements: 3.2, 3.3, 3.4, 3.5, 3.6, 3.7_

  - [ ] 13.3 Implement Status Update Controls (Agent/Admin only)
    - Status transition buttons based on current status (`Open → In Progress`, `In Progress → Resolved`)
    - Admin-only "Reopen" button for resolved tickets
    - `PATCH /api/tickets/{id}/status/` on click; update UI on success
    - _Requirements: 4.1, 4.2, 4.4_

- [ ] 14. Implement React frontend — Analytics Dashboard (Admin only)
  - Fetch data from `GET /api/analytics/`
  - Display bar/pie charts for tickets by category, status, priority (use `recharts` or `chart.js`)
  - Display average resolution time (hours)
  - Display 30-day daily ticket volume sparkline
  - Display AI acceptance rate as percentage
  - Date range filter inputs (start date, end date) that re-fetch analytics on change
  - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7_

- [ ] 15. Final checkpoint — Ensure all tests pass and components are wired together
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation at key milestones
- Property tests use **Hypothesis** with `max_examples=100` minimum
- Unit tests use **pytest-django** with `factory_boy` for test data
- External services (AI API, SendGrid, Redis channel layer) are mocked in all unit and property tests
- Integration tests for timing requirements (2.7, 5.3) require a running Celery worker and are separate from the main test suite

## Task Dependency Graph

```mermaid
graph TD
    T1["1. Scaffold Django project"]
    T2["2. User model & auth"]
    T3["3. Ticket data models"]
    T4["4. Ticket REST API"]
    T5["5. Checkpoint — backend API"]
    T6["6. AI analysis Celery task"]
    T7["7. Email notification tasks"]
    T8["8. WebSocket layer"]
    T9["9. Analytics API"]
    T10["10. Checkpoint — all backend"]
    T11["11. React — setup & auth"]
    T12["12. React — ticket submission & list"]
    T13["13. React — ticket detail & agent response"]
    T14["14. React — Analytics Dashboard"]
    T15["15. Final checkpoint"]

    T1 --> T2
    T1 --> T3
    T2 --> T4
    T3 --> T4
    T4 --> T5
    T5 --> T6
    T5 --> T7
    T5 --> T8
    T5 --> T9
    T6 --> T10
    T7 --> T10
    T8 --> T10
    T9 --> T10
    T10 --> T11
    T11 --> T12
    T12 --> T13
    T10 --> T14
    T13 --> T14
    T13 --> T15
    T14 --> T15
```

```json
{
  "waves": [
    { "wave": 1, "tasks": ["1"] },
    { "wave": 2, "tasks": ["2", "3"] },
    { "wave": 3, "tasks": ["4"] },
    { "wave": 4, "tasks": ["5"] },
    { "wave": 5, "tasks": ["6", "7", "8", "9"] },
    { "wave": 6, "tasks": ["10"] },
    { "wave": 7, "tasks": ["11"] },
    { "wave": 8, "tasks": ["12"] },
    { "wave": 9, "tasks": ["13"] },
    { "wave": 10, "tasks": ["14"] },
    { "wave": 11, "tasks": ["15"] }
  ]
}
```
