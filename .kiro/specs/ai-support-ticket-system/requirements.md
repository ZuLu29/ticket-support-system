# Requirements Document

## Introduction

The AI-Assisted Support Ticket System is a web application that enables users to submit support tickets and receive AI-powered assistance. When a ticket is submitted, an AI model (OpenAI or Gemini) automatically categorizes the ticket, assigns a priority level, and generates a suggested reply. Support agents and administrators review tickets alongside the AI suggestions, and can accept, edit, or override them. The system tracks ticket status through a defined lifecycle, sends email notifications on status changes, provides an analytics dashboard, and delivers real-time updates via WebSocket.

This project is designed as a portfolio piece demonstrating full-stack development with AI integration, using Django (Python) for the backend, PostgreSQL for persistence, React for the frontend, OpenAI or Gemini for AI features, and SendGrid for transactional email.

---

## Glossary

- **User**: An authenticated person who submits support tickets.
- **Agent**: An authenticated staff member who reviews, responds to, and resolves tickets.
- **Admin**: An authenticated superuser who manages agents, users, and system configuration.
- **Ticket**: A support request submitted by a User, containing a subject and description.
- **Category**: A classification label applied to a Ticket. Valid values: `Bug`, `Billing`, `Technical`, `General`.
- **Priority**: An urgency level applied to a Ticket. Valid values: `Low`, `Medium`, `High`, `Urgent`.
- **Status**: The current lifecycle state of a Ticket. Valid values: `Open`, `In Progress`, `Resolved`.
- **AI_Service**: The external AI model integration (OpenAI or Gemini) responsible for auto-categorization, priority assignment, and reply suggestion.
- **Notification_Service**: The SendGrid-based email delivery component.
- **Analytics_Dashboard**: The UI component that displays aggregated ticket metrics.
- **WebSocket_Server**: The server-side component that pushes real-time ticket updates to connected clients.
- **AI_Suggestion**: The AI-generated output for a Ticket, comprising a suggested Category, Priority, and reply text.
- **Agent_Response**: The final reply sent to the User, which may be the accepted, edited, or overridden AI_Suggestion.

---

## Requirements

### Requirement 1: User Ticket Submission

**User Story:** As a User, I want to submit a support ticket with a subject and description, so that I can request help and have my issue tracked.

#### Acceptance Criteria

1. THE Ticket_Form SHALL require a non-empty subject field of at most 255 characters.
2. THE Ticket_Form SHALL require a non-empty description field of at most 5000 characters.
3. WHEN a User submits a valid Ticket, THE System SHALL persist the Ticket to the database with Status set to `Open` and a creation timestamp.
4. IF a User submits a Ticket with a missing or empty subject or description, THEN THE System SHALL return a descriptive validation error without persisting the Ticket.
5. WHEN a Ticket is successfully created, THE System SHALL return the created Ticket's unique identifier to the User.

---

### Requirement 2: AI-Powered Ticket Analysis

**User Story:** As an Agent, I want the system to automatically analyze each new ticket, so that I can quickly understand its category, priority, and a suggested reply without reading every ticket from scratch.

#### Acceptance Criteria

1. WHEN a Ticket is persisted with Status `Open`, THE AI_Service SHALL analyze the Ticket's subject and description and produce an AI_Suggestion containing a Category, a Priority, and a suggested reply text.
2. THE AI_Service SHALL assign exactly one Category from the set: `Bug`, `Billing`, `Technical`, `General`.
3. THE AI_Service SHALL assign exactly one Priority from the set: `Low`, `Medium`, `High`, `Urgent`.
4. THE AI_Service SHALL generate a suggested reply text of at most 2000 characters.
5. WHEN the AI_Service produces an AI_Suggestion, THE System SHALL persist the AI_Suggestion linked to the Ticket.
6. IF the AI_Service call fails or returns an invalid response, THEN THE System SHALL persist the Ticket without an AI_Suggestion and log the error, so that the Ticket remains accessible to Agents.
7. THE AI_Service SHALL complete analysis and persist the AI_Suggestion within 30 seconds of Ticket creation.

---

### Requirement 3: Agent Ticket Review and Response

**User Story:** As an Agent, I want to review a ticket alongside its AI suggestion and then accept, edit, or override the suggestion, so that I can send an accurate and helpful response to the User.

#### Acceptance Criteria

1. WHEN an Agent opens a Ticket, THE System SHALL display the Ticket's subject, description, Status, Category, Priority, and the associated AI_Suggestion (if present).
2. THE Agent_Interface SHALL provide controls to accept the AI_Suggestion as the Agent_Response without modification.
3. THE Agent_Interface SHALL provide controls to edit the AI_Suggestion text before submitting it as the Agent_Response.
4. THE Agent_Interface SHALL provide controls to discard the AI_Suggestion and compose an original Agent_Response.
5. THE Agent_Interface SHALL allow the Agent to override the AI-assigned Category and Priority before submitting the Agent_Response.
6. WHEN an Agent submits an Agent_Response, THE System SHALL persist the Agent_Response linked to the Ticket and record whether the AI_Suggestion was accepted, edited, or overridden.
7. WHEN an Agent submits an Agent_Response, THE System SHALL update the Ticket Status to `In Progress` if it was previously `Open`.

---

### Requirement 4: Ticket Status Lifecycle Management

**User Story:** As an Agent, I want to update the status of a ticket through its lifecycle, so that Users and Agents always know the current state of each issue.

#### Acceptance Criteria

1. THE System SHALL enforce the following Status transitions: `Open` → `In Progress`, `In Progress` → `Resolved`.
2. IF an Agent attempts a Status transition not in the allowed set, THEN THE System SHALL return an error and leave the Ticket Status unchanged.
3. WHEN an Agent marks a Ticket as `Resolved`, THE System SHALL record a resolution timestamp on the Ticket.
4. THE System SHALL allow an Admin to reopen a `Resolved` Ticket by transitioning its Status back to `Open`.
5. WHEN a Ticket Status changes, THE System SHALL persist the new Status and the timestamp of the change.

---

### Requirement 5: Email Notifications via SendGrid

**User Story:** As a User, I want to receive email notifications when my ticket status changes, so that I stay informed without having to check the system manually.

#### Acceptance Criteria

1. WHEN a Ticket Status changes to `In Progress`, THE Notification_Service SHALL send an email to the User who submitted the Ticket informing them that their ticket is being reviewed.
2. WHEN a Ticket Status changes to `Resolved`, THE Notification_Service SHALL send an email to the User who submitted the Ticket including the Agent_Response text.
3. THE Notification_Service SHALL send notification emails within 60 seconds of the triggering Status change.
4. IF the Notification_Service fails to deliver an email, THEN THE System SHALL log the failure with the Ticket identifier and recipient address, and the Ticket Status change SHALL remain persisted.
5. THE Notification_Service SHALL use SendGrid as the email delivery provider.
6. WHEN a Ticket is created, THE Notification_Service SHALL send a confirmation email to the User acknowledging receipt of the Ticket and providing the Ticket identifier.

---

### Requirement 6: Real-Time Updates via WebSocket

**User Story:** As an Agent, I want to see ticket updates in real time without refreshing the page, so that I can respond to new and changing tickets promptly.

#### Acceptance Criteria

1. WHEN a new Ticket is created, THE WebSocket_Server SHALL broadcast a notification to all connected Agents and Admins.
2. WHEN a Ticket Status changes, THE WebSocket_Server SHALL broadcast the updated Ticket data to all connected Agents and Admins.
3. WHEN an AI_Suggestion is persisted for a Ticket, THE WebSocket_Server SHALL broadcast the AI_Suggestion to all connected Agents and Admins viewing that Ticket.
4. WHILE a User is connected and viewing their own Ticket, THE WebSocket_Server SHALL push Status change notifications to that User in real time.
5. IF a WebSocket connection is lost, THE System SHALL allow the client to reconnect and receive the current state of relevant Tickets upon reconnection.

---

### Requirement 7: Analytics Dashboard

**User Story:** As an Admin, I want to view aggregated ticket metrics, so that I can monitor support team performance and identify trends.

#### Acceptance Criteria

1. THE Analytics_Dashboard SHALL display the total count of Tickets grouped by Category.
2. THE Analytics_Dashboard SHALL display the total count of Tickets grouped by Status.
3. THE Analytics_Dashboard SHALL display the total count of Tickets grouped by Priority.
4. THE Analytics_Dashboard SHALL display the average resolution time in hours, calculated as the mean of (resolution timestamp − creation timestamp) for all Tickets with Status `Resolved`.
5. THE Analytics_Dashboard SHALL display the count of Tickets created per day for the most recent 30 days.
6. WHEN an Admin applies a date range filter, THE Analytics_Dashboard SHALL recalculate and display all metrics using only Tickets created within the specified date range.
7. THE Analytics_Dashboard SHALL display the AI suggestion acceptance rate, calculated as the percentage of Agent_Responses where the AI_Suggestion was accepted without modification.

---

### Requirement 8: Authentication and Role-Based Access Control

**User Story:** As a system operator, I want role-based access control, so that Users, Agents, and Admins can only perform actions appropriate to their role.

#### Acceptance Criteria

1. THE System SHALL support three roles: `User`, `Agent`, and `Admin`.
2. WHEN an unauthenticated request is made to any protected endpoint, THE System SHALL return a 401 Unauthorized response.
3. WHEN an authenticated User attempts to access Agent-only or Admin-only resources, THE System SHALL return a 403 Forbidden response.
4. THE System SHALL allow Users to view and submit only their own Tickets.
5. THE System SHALL allow Agents to view all Tickets, submit Agent_Responses, and update Ticket Status.
6. THE System SHALL allow Admins to perform all Agent actions, manage user accounts, and access the Analytics_Dashboard.
7. WHEN a User registers, THE System SHALL assign the `User` role by default.
