# Database review (Sprint 2)

**Author:** Iwegbu Stephen (2528167) · **Date:** 2 December 2026 · **Requested by:** Francis Morrissey (Product Owner), Sprint 2 Goal card, section 2

**Result:** the schema is close to Third Normal Form, and bookings already reference requests and centres by foreign key instead of copying them. The review found three defects, all fixed in this change: SQLite was not enforcing foreign keys, category and priority were not limited to their allowed values, and requests had no creation time. Five further points are recorded below as accepted trade-offs or recommendations for their owners.

## Entities and relationships

```mermaid
erDiagram
    CENTRES ||--o{ BOOKINGS : "has"
    SUPPORT_REQUESTS ||--o{ BOOKINGS : "is booked by"
    SUPPORT_REQUESTS ||--o{ SUGGESTIONS : "receives"
    CENTRES |o--o{ SUGGESTIONS : "may be suggested in"
    AUDIT_ENTRIES }o..o| SUPPORT_REQUESTS : "item_type + item_id (no FK, by design)"
    AUDIT_ENTRIES }o..o| BOOKINGS : "item_type + item_id"
    AUDIT_ENTRIES }o..o| SUGGESTIONS : "item_type + item_id"

    CENTRES {
        int id PK
        string name UK
        string area
        int capacity "CHECK >= 0"
        bool is_open
    }
    SUPPORT_REQUESTS {
        int id PK
        string requester_name
        string area
        string description
        string status "CHECK pending, in_progress, completed"
        string category "CHECK (new)"
        string priority "CHECK (new)"
        bool emergency_flag "derived, US10e"
        text emergency_terms "JSON list, derived"
        datetime created_at "new, US12c"
    }
    BOOKINGS {
        int id PK
        int centre_id FK
        int support_request_id FK
        string status "CHECK active, cancelled"
        string created_by
    }
    SUGGESTIONS {
        int id PK
        int support_request_id FK
        int centre_id FK "nullable"
        string status "CHECK"
        string provenance "CHECK"
        string category
        string priority
        datetime created_at
        datetime decided_at
    }
    AUDIT_ENTRIES {
        int id PK
        string actor
        string item_type "CHECK"
        int item_id
        string action
        text old_value "JSON"
        text new_value "JSON"
        datetime created_at
    }
```

## Normalisation check

| Table | Key | 3NF? | Notes |
| --- | --- | --- | --- |
| centres | id; name unique | Yes | Remaining places are counted from active bookings, not stored, so there is no total to fall out of step |
| support_requests | id | Yes, with one accepted exception | `emergency_flag` and `emergency_terms` are derived from the description and the protocol file. They are stored so the queue can filter on them and the audit trail can record changes, and they are recomputed on every save |
| bookings | id | Yes | Holds foreign keys to the request and the centre, not copies of their data |
| suggestions | id | Yes | Kept separate from the request, so an AI suggestion never changes confirmed data until staff decide |
| audit_entries | id | Yes | Append-only; values before and after are stored as JSON snapshots |

## Findings

| # | Finding | Evidence | Decision |
| --- | --- | --- | --- |
| F1 | **SQLite was not enforcing foreign keys.** SQLite ignores FOREIGN KEY rules unless each connection switches them on. | `PRAGMA foreign_keys` returned 0, and a booking for centre 999 and request 999 (neither exists) was accepted | **Fixed.** `shared/db.py` switches enforcement on for every SQLite connection. `migrations/env.py` switches it off only while a migration rebuilds tables, then back on |
| F2 | **Category and priority were not limited in the database**, unlike status. Only the API checked them. | A request with category `not_a_category` and priority `urgent` was accepted by a direct insert | **Fixed.** Check constraints added in migration `41807dfdfe56` |
| F3 | **Support requests had no creation time**, so US12c (age of unresolved requests) could not work | No `created_at` column | **Fixed.** `created_at` added (US12c). Requests saved before this change keep an empty value, reported as "Creation time not recorded" rather than a guessed time |
| F4 | A support request can hold **more than one active booking**. Nothing in the database or the service prevents it. | No unique rule on (support_request_id, status = active) | **Recommendation for bookings and US10f:** confirm with the Product Owner whether one request may hold several places. If not, add a partial unique index and a service check |
| F5 | Suggestion `category` and `priority` have **no check constraints**. | Only `status` and `provenance` are checked | **Recommendation for the AI slice (Kayode):** add the same allowed values as support requests |
| F6 | Bookings have **no creation or change time**. | No timestamps on `bookings` | **Recommendation:** add `created_at`. It will help the centre-closure change request show when bookings were moved (the audit trail already records who) |
| F7 | `area` is **free text in two tables** (centres and requests). | No areas table | **Accepted for now.** There is no update anomaly while areas are entered freely. If the Product Owner fixes a list of areas, move them to a lookup table |
| F8 | The audit trail points at items by **type and id, without a foreign key**. | `item_type` + `item_id` | **Accepted by design.** The trail is append-only and must outlive the records it describes |
| F9 | **Users are not stored in the Flask database.** `created_by`, `decided_by` and `actor` are usernames. | Django owns accounts; the API trusts the authenticated actor headers | **Accepted.** It matches the architecture (Django handles sign-in; the API checks roles: US06a) |

## Process note for migrations

Alembic's autogenerate **does not detect check constraints**. When this migration was generated, it added `created_at` but missed both new constraints, which were then written by hand. Review every generated migration before committing it, and announce it at the Daily Scrum (team ground rule).

## Verification

- `api/tests/test_database_integrity.py`: 9 tests. Foreign keys are on; orphan bookings and suggestions are refused; a request with bookings cannot be deleted; category and priority outside the allowed lists are refused; valid rows are accepted; migrations upgrade, downgrade and upgrade again with data present and leave foreign keys on.
- `api/tests/test_request_age.py`: 15 tests for US12c.
- Full check: lint, type check, 313 API tests, 33 UI tests, 99% coverage, no known vulnerabilities.
