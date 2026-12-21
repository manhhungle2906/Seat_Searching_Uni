# CampusReserve
### Distributed University Resource Booking Platform

> A distributed university resource booking platform that enables students, lecturers, university scheduling teams, and administrators to discover, reserve, and manage university facilities across multiple campuses.

---

# 1. Project Overview

CampusReserve is a web-based distributed resource booking platform designed for universities with multiple campuses.

The system allows users to search for available university facilities, reserve study rooms, request lecture rooms, and manage equipment across different campuses through a unified interface.

The prototype focuses on demonstrating a real distributed database architecture rather than simply building a frontend application.

The initial deployment includes three university campuses:

- Helsinki
- Tampere
- Turku

Each campus has its own independent PostgreSQL database, together with a dedicated read replica.

The system must demonstrate:

- Distributed database architecture.
- Horizontal data partitioning by campus.
- Asynchronous database replication.
- Real database operations.
- Cross-campus resource discovery.
- Role-based access control.
- Reservation conflict prevention.
- Administrative resource management.
- University scheduling and room allocation.

**Important:** This is an academic prototype for the Data-Intensive Systems course. The architecture and functionality must follow the Part 1 design as closely as possible.

# 2. Mandatory Agent Skills

Before developing the application, install and use the following skills.

```bash
npx skills add https://github.com --skill ui-ux-pro-max

npx skills add https://github.com/anthropics/skills --skill frontend-design

npx skills add https://github.com/vercel-labs/agent-skills --skill web-design-guidelines

npx skills add https://github.com/vercel-labs/agent-skills --skill vercel-react-best-practices
```

## Skill responsibilities

| Skill | Responsibility |
|---|---|
| UI UX Pro Max | UI/UX research, design systems, visual consistency |
| Frontend Design | High-quality frontend design and implementation |
| Web Design Guidelines | Accessibility, usability, responsive design |
| Vercel React Best Practices | React architecture, performance, component optimization |

The agent must read and apply the installed skill instructions before implementing the relevant components.

Do not simply install the skills and ignore their recommendations.

# 3. Technology Stack

Use the following technology stack unless a technical limitation requires a documented alternative.

## Frontend

- React
- TypeScript
- Vite
- Tailwind CSS
- shadcn/ui
- Lucide React
- React Router
- TanStack Query
- React Hook Form
- Zod
- Recharts

## Backend

- Python
- FastAPI
- SQLAlchemy
- Pydantic
- PostgreSQL
- JWT authentication
- Alembic migrations

## Distributed Database Infrastructure

- PostgreSQL 16 or a compatible stable version.
- Docker.
- Docker Compose.
- PostgreSQL Streaming Replication.
- Write-Ahead Logging (WAL).
- Asynchronous replication.

## Development Tools

- Git
- Docker Desktop
- Cursor IDE
- Postman or Swagger UI

Do not introduce unnecessary technologies or microservices. Prioritize a reliable, understandable architecture that can be demonstrated and explained during the course assessment.

# 4. Distributed Database Architecture

This is the most important part of the project.

The system must contain six physically separate PostgreSQL database instances.

## 4.1 Database topology

| Campus | Primary Database | Replica |
|---|---|---|
| Helsinki | db-helsinki-primary | db-helsinki-replica |
| Tampere | db-tampere-primary | db-tampere-replica |
| Turku | db-turku-primary | db-turku-replica |

Each campus has an independent primary database and an asynchronous replica.

All six instances must run as separate Docker containers.

The databases may run on the same local machine, but they must be separate database instances, not merely different schemas inside one PostgreSQL server.

## 4.2 Architecture diagram

```text
                   USERS
                     |
                     v
             REACT FRONTEND
                     |
                     v
              FASTAPI BACKEND
                     |
              DATABASE ROUTER
                     |
       +-------------+-------------+
       |             |             |
       v             v             v
   HELSINKI       TAMPERE        TURKU
    PRIMARY        PRIMARY       PRIMARY
       |             |             |
       | WAL         | WAL         | WAL
       v             v             v
    REPLICA        REPLICA       REPLICA
```

## 4.3 Database routing rules

Implement a database routing service in the backend.

Rules:

1. Every resource belongs to exactly one campus.
2. A reservation must be stored in the database belonging to the resource's campus.
3. Reading data for one campus should query that campus.
4. Searching All Campuses should query all three campus databases and merge the results.
5. Writes must always go to the appropriate primary database.
6. Read replicas should be used for suitable read-only operations.
7. Reservation availability checks must read from the primary to avoid stale availability information.
8. If one campus becomes unavailable, the other campuses should remain operational.

Never distribute a single reservation across multiple campus databases.

# 5. Horizontal Partitioning

Use horizontal partitioning based on campus ownership.

Example:

| Database | Stored data |
|---|---|
| Helsinki | Helsinki resources, reservations, maintenance |
| Tampere | Tampere resources, reservations, maintenance |
| Turku | Turku resources, reservations, maintenance |

Example:

A Helsinki student booking a study room in Tampere must create the reservation inside the Tampere database.

The user's university identity is managed by the shared authentication service. Campus databases store the relevant user ID rather than independently storing user passwords.

Use consistent identifiers across the system.

The backend must determine database ownership using the campus ID associated with the resource.

# 6. Data Model

Implement the following conceptual entities.

## Shared university identity

### User

- user_id
- full_name
- university_email
- password_hash
- role
- home_campus_id
- is_active
- created_at

### Campus

- campus_id
- campus_name
- city
- university_name

The shared identity service should not duplicate user passwords across campus databases.

## Campus databases

### Resource

- resource_id
- campus_id
- resource_type_id
- resource_name
- description
- capacity
- location
- status
- created_at

### ResourceType

- resource_type_id
- name
- category

Examples:

- Study Room
- Lecture Room
- Meeting Room
- Projector
- Computer
- Other Equipment

### Reservation

- reservation_id
- user_id
- resource_id
- reservation_date
- start_time
- end_time
- status
- purpose
- created_at

### Maintenance

- maintenance_id
- resource_id
- start_date
- end_date
- description
- status

## Additional scheduling functionality

Implement scheduling functionality to address the university scheduling team's priority in lecture-room allocation.

### BookingRequest

- request_id
- user_id
- resource_id
- requested_date
- start_time
- end_time
- purpose
- status
- reviewed_by
- created_at

Possible statuses:

- Pending
- Approved
- Rejected
- Cancelled

The scheduling workflow must distinguish between ordinary study-room reservations and centrally managed lecture-room allocations.

# 7. User Roles and Booking Policies

Implement Role-Based Access Control (RBAC).

There are four primary roles.

## 7.1 Student

Students can:

- Search resources across campuses.
- View resource availability.
- Book available study rooms.
- Reserve eligible equipment.
- View their booking history.
- Cancel their own reservations.

Students cannot:

- Modify university resources.
- Approve booking requests.
- Manage lecture-room allocations.

## 7.2 Lecturer

Lecturers can:

- Search resources.
- View their reservations.
- Request lecture-room bookings.
- Request meeting rooms.
- Reserve eligible teaching equipment.
- Cancel their own eligible reservations.

Important policy:

Lecturers must not freely compete for the best lecture rooms.

Lecture-room allocation must follow university scheduling policies and be centrally coordinated by the University Scheduling Team.

## 7.3 University Scheduling Team

This role has priority in university lecture-room allocation.

Members can:

- View all lecture-room availability.
- Review lecturer booking requests.
- Approve or reject lecture-room requests.
- Allocate lecture rooms according to course schedules.
- Consider course enrolment and room capacity.
- Resolve scheduling conflicts.
- Modify centrally managed lecture-room schedules.

Scheduling permissions must be enforced by the backend, not only by hiding frontend buttons.

## 7.4 Campus Administrator

Administrators can:

- Add resources.
- Edit resource information.
- Delete or deactivate resources when appropriate.
- Manage equipment.
- Update resource availability.
- Schedule maintenance.
- View campus-level resource information.

An administrator must only manage campuses for which they have permission.

# 8. Main User Scenarios

At least the following scenarios must work end-to-end.

## Scenario 1: Student searches and books a study room

1. Student logs in.
2. Student selects a campus or All Campuses.
3. Student selects resource type, date, and time.
4. Backend queries the relevant campus databases.
5. Frontend displays available resources.
6. Student selects a study room.
7. Backend checks availability again against the primary database.
8. The reservation is saved.
9. Student receives a confirmation.
10. The booking appears in the student's reservation history.

## Scenario 2: Lecturer requests a lecture room

1. Lecturer logs in.
2. Lecturer searches for lecture rooms.
3. Lecturer selects a suitable room.
4. Lecturer submits a booking request.
5. The request is stored in the resource-owning campus database.
6. The University Scheduling Team receives the request.
7. The scheduling team reviews and approves or rejects it.
8. If approved, the reservation is created.
9. Lecturer can view the updated request status.

## Scenario 3: University Scheduling Team manages room allocation

1. Scheduling team logs in.
2. Views pending requests.
3. Checks room capacity and existing schedules.
4. Approves, rejects, or modifies eligible allocations.
5. Backend checks for overlapping reservations.
6. Changes are saved to the correct campus primary database.

## Scenario 4: Administrator manages resources

1. Administrator logs in.
2. Opens the resource management dashboard.
3. Selects an authorized campus.
4. Adds a room or equipment.
5. Updates resource information.
6. Marks a resource unavailable for maintenance.
7. Changes are persisted in the corresponding campus database.

# 9. Frontend Design Requirements

The frontend should look and feel like a professional university SaaS platform.

Avoid generic student-project interfaces.

## Visual direction

Design inspiration:

- Modern SaaS dashboards.
- Professional university platforms.
- Clean enterprise interfaces.
- Premium productivity applications.

Recommended visual characteristics:

- Clean white or soft neutral backgrounds.
- Deep navy and blue as primary colors.
- Subtle shadows.
- Consistent spacing.
- Rounded cards.
- Clear typography.
- Professional data tables.
- Well-designed empty states.
- Meaningful loading states.
- Responsive layouts.

Avoid:

- Excessive gradients.
- Excessive animations.
- Random colors.
- Oversized headings.
- Unnecessary decorative elements.
- Inconsistent buttons.
- Fake interactive elements.

## Required pages

### 1. Login Page

- University branding.
- Email and password fields.
- Password visibility toggle.
- Login validation.
- Role-based redirection.

### 2. Student Dashboard

- Welcome section.
- Quick booking actions.
- Upcoming reservations.
- Recent booking history.
- Resource availability summary.

### 3. Resource Search

- Campus selector.
- Resource type selector.
- Date picker.
- Time selector.
- Capacity filters.
- Search results.
- Availability indicators.
- Booking actions.

### 4. Reservation Page

- Resource information.
- Selected campus.
- Date and time selection.
- Booking summary.
- Confirmation dialog.

### 5. Scheduling Dashboard

- Pending lecturer requests.
- Lecture-room availability.
- Course allocation overview.
- Capacity information.
- Approve/reject actions.
- Scheduling conflict indicators.

### 6. Administrator Dashboard

- Total resources.
- Available resources.
- Occupied resources.
- Maintenance resources.
- Resource management table.
- Add/edit resource dialogs.

### 7. Booking History

- Reservation list.
- Reservation status.
- Campus information.
- Cancellation actions.
- Search and filtering.

Every button that appears interactive must perform a real action.

# 10. Backend API Requirements

Create RESTful API endpoints.

Suggested endpoint structure:

```text
/api/auth/login
/api/auth/register
/api/auth/me

/api/campuses
/api/resources
/api/resources/search
/api/resources/{resource_id}

/api/reservations
/api/reservations/{reservation_id}
/api/reservations/{reservation_id}/cancel

/api/booking-requests
/api/booking-requests/{request_id}
/api/booking-requests/{request_id}/approve
/api/booking-requests/{request_id}/reject

/api/maintenance
/api/admin/resources
/api/admin/resources/{resource_id}

/api/system/databases
/api/system/replication-status
/api/system/health
```

The API must:

- Validate every request.
- Enforce role permissions.
- Return appropriate HTTP status codes.
- Handle database connection failures.
- Provide meaningful error messages.
- Never trust frontend authorization alone.

Use FastAPI Swagger documentation for demonstrating backend functionality.

# 11. Replication Requirements

Use PostgreSQL Streaming Replication with asynchronous replication.

Each campus primary database must replicate its changes to its corresponding replica through WAL.

Example:

```text
Helsinki Primary
       |
       | WAL Streaming
       v
Helsinki Replica

Tampere Primary
       |
       | WAL Streaming
       v
Tampere Replica

Turku Primary
       |
       | WAL Streaming
       v
Turku Replica
```

Requirements:

1. Primary databases accept writes.
2. Replica databases receive changes from their corresponding primary.
3. Suitable read-only queries can use replicas.
4. Booking transactions must use primary databases.
5. Replication status must be observable.
6. Replication lag should be monitored where possible.
7. The system must demonstrate that inserting data into a primary eventually makes it visible in its replica.

Provide a database monitoring interface showing:

- Campus name.
- Primary status.
- Replica status.
- Replication connection.
- Replication lag when available.
- Last successful health check.

Do not simulate replication by manually copying records. Implement actual PostgreSQL replication.

Document the failover limitations of the prototype. Do not claim automatic failover unless it is genuinely implemented and tested.

# 12. Concurrency Control and Deadlocks

Prevent double booking.

Example:

Two students attempt to book the same room for the same time slot.

The system must ensure that only one reservation succeeds.

Implement:

- Database transactions.
- Appropriate row-level locking.
- Availability rechecking on the primary database.
- Conflict validation.
- Database constraints where applicable.
- Transaction rollback on failure.

Use a consistent locking order to reduce deadlock risks.

Handle PostgreSQL deadlock errors and return meaningful responses.

For time intervals, ensure that overlapping reservations cannot be confirmed for the same resource.

# 13. Mock Data Requirements

The system must contain enough data to demonstrate realistic operations.

Do not create only a few records.

Recommended initial dataset:

| Entity | Suggested quantity |
|---|---:|
| Campuses | 3 |
| Users | 30–50 |
| Study rooms | 30 |
| Lecture rooms | 24 |
| Meeting rooms | 18 |
| Equipment resources | 45 |
| Reservations | 300–500 |
| Maintenance records | 30–50 |
| Booking requests | 30–50 |

Distribute resource data across all three campuses.

Use realistic:

- Resource names.
- Room capacities.
- Booking dates.
- Reservation time slots.
- Equipment categories.
- Maintenance periods.
- User roles.

Provide seed scripts so that the complete dataset can be regenerated.

Include demo accounts for all four roles and document their login credentials in the local development README or demo guide.

Never use real personal information.

# 14. Security Requirements

Implement:

- Password hashing.
- JWT-based authentication.
- HTTPS-ready configuration.
- Backend role validation.
- Campus-level authorization.
- SQL injection protection through parameterized ORM queries.
- Input validation.
- Restricted database accounts.
- Environment variables for secrets.

Do not hardcode production passwords, JWT secrets, or database credentials in source code.

# 15. Docker and Local Development

The project must be runnable locally with Docker Compose.

Suggested infrastructure:

```text
campusreserve/
│
├── frontend/
│
├── backend/
│   ├── app/
│   ├── api/
│   ├── models/
│   ├── services/
│   ├── database/
│   ├── schemas/
│   └── main.py
│
├── database/
│   ├── init/
│   ├── migrations/
│   ├── seeds/
│   └── replication/
│
├── docs/
│
├── docker-compose.yml
├── .env.example
├── README.md
└── .gitignore
```

Use Docker Compose to manage:

- Frontend.
- Backend.
- Shared authentication database.
- Helsinki primary and replica.
- Tampere primary and replica.
- Turku primary and replica.

If shared identity is implemented using a separate PostgreSQL instance, document it clearly. It does not replace the six campus database instances.

Provide persistent Docker volumes.

The entire system should be started using:

```bash
docker compose up --build -d
```

Provide a documented command for stopping the application:

```bash
docker compose down
```

Do not delete database volumes when stopping the application unless explicitly requested.

# 16. Database Monitoring and Demonstration

This section is especially important for the course assessment.

Build a simple database monitoring page.

The page should demonstrate:

1. Three independent campus databases.
2. Separate primary and replica instances.
3. Database health.
4. Data ownership by campus.
5. Replication status.
6. Actual database routing.

Include a demonstration workflow:

### Test A: Horizontal Partitioning

- Create a resource in Helsinki.
- Verify that it exists in Helsinki's primary database.
- Verify that it does not exist in Tampere or Turku.
- Repeat for the other campuses.

### Test B: Cross-Campus Search

- Search for resources in All Campuses.
- Confirm that results come from all three databases.
- Select one specific campus.
- Confirm that only the selected campus is queried.

### Test C: Replication

- Insert a resource into Helsinki Primary.
- Query Helsinki Replica.
- Verify that the record eventually appears.
- Show the PostgreSQL replication status.

### Test D: Reservation Conflict

- Submit two overlapping reservation requests for the same room.
- Confirm that only one succeeds.
- Verify that the database remains consistent.

### Test E: Campus Isolation

- Make one campus database unavailable.
- Confirm that the remaining campuses continue working.
- Display a clear warning that results from the unavailable campus are incomplete.

Restore the database after the demonstration.

# 17. Testing Requirements

Create automated tests for:

- Authentication.
- Role-based authorization.
- Resource search.
- Cross-campus routing.
- Resource creation.
- Reservation creation.
- Reservation cancellation.
- Booking approval.
- Booking conflicts.
- Campus isolation.
- Replication verification.

Prioritize backend tests.

Use realistic test data and document how to execute the tests.

# 18. Implementation Strategy

Develop the application in the following order.

## Phase 1: Infrastructure

- Create the project structure.
- Configure Docker Compose.
- Create the shared authentication database if required.
- Configure three campus primary databases.
- Configure three asynchronous replicas.
- Verify database connections.

## Phase 2: Backend

- Implement database connection management.
- Implement campus-based routing.
- Create database models and migrations.
- Implement authentication.
- Implement RBAC.
- Implement resource APIs.
- Implement reservation APIs.
- Implement scheduling workflows.
- Implement concurrency control.

## Phase 3: Data

- Create seed scripts.
- Generate realistic mock data.
- Populate all campus databases.
- Verify horizontal partitioning.
- Verify replication.

## Phase 4: Frontend

- Establish a consistent design system.
- Create login and role-based dashboards.
- Implement resource search.
- Implement reservations.
- Implement scheduling management.
- Implement administrator tools.
- Implement database monitoring.

## Phase 5: Integration

- Connect frontend to actual backend APIs.
- Remove mock-only interactions.
- Test all user scenarios.
- Verify database operations.
- Fix integration errors.

## Phase 6: Final Verification

- Test Docker startup.
- Test database separation.
- Test replication.
- Test concurrency.
- Test role permissions.
- Test failure handling.
- Prepare demonstration instructions.

Do not skip infrastructure or backend verification to focus on visual design.

# 19. Academic Assessment Priorities

The project will be assessed primarily on backend and distributed database functionality.

Prioritize the following:

| Priority | Assessment area |
|---|---|
| Critical | Six separate PostgreSQL instances |
| Critical | Actual asynchronous replication |
| Critical | Horizontal partitioning |
| Critical | Real database reads and writes |
| Critical | Reservation conflict prevention |
| High | Cross-campus database routing |
| High | Role-based access control |
| High | Scheduling team workflow |
| High | Realistic mock data |
| Medium | Frontend design quality |
| Medium | Database monitoring |
| Medium | Documentation and testing |

A visually attractive frontend cannot compensate for a non-functional distributed database architecture.

# 20. Development Rules for the Cursor Agent

Follow these rules throughout development:

1. Read this README before making architectural decisions.
2. Follow the Part 1 CampusReserve design.
3. Preserve the three-campus distributed database architecture.
4. Do not replace distributed databases with one database containing three schemas.
5. Do not simulate replication using frontend state or manual data copying.
6. Do not use hardcoded mock data as a replacement for actual backend functionality.
7. Keep frontend, backend, and database responsibilities separate.
8. Use reusable components and maintainable code.
9. Follow the installed UI/UX and React skills.
10. Prioritize security and data consistency.
11. Document any necessary deviation from the original architecture.
12. Do not claim that a feature works until it has been tested.
13. Fix errors before moving to the next implementation phase.
14. Keep the application runnable throughout development.
15. Do not introduce unnecessary complexity.

## Definition of Done

The prototype is considered complete only when:

- [ ] The frontend runs successfully.
- [ ] The backend runs successfully.
- [ ] Three independent campus primary databases work.
- [ ] Three corresponding PostgreSQL replicas work.
- [ ] Asynchronous WAL replication is verified.
- [ ] Horizontal partitioning is verified.
- [ ] Cross-campus search works.
- [ ] Users can create and view reservations.
- [ ] Users can modify or cancel eligible reservations.
- [ ] Booking conflicts are prevented.
- [ ] Scheduling team approval works.
- [ ] Administrators can manage resources.
- [ ] Role-based permissions are enforced by the backend.
- [ ] Sufficient mock data is available.
- [ ] Docker Compose starts the complete system.
- [ ] The database monitoring page displays real information.
- [ ] The main user scenarios can be demonstrated.

---

**Project name:** CampusReserve

**Course:** Data-Intensive Systems

**Project type:** Distributed Database Prototype

**Architecture:** React + FastAPI + PostgreSQL + Docker

**Database strategy:** Horizontal partitioning by campus + asynchronous streaming replication.

**Primary objective:** Demonstrate a functional distributed university resource booking system with real backend operations and a professional user interface.