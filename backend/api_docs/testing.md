# Backend API Testing Documentation

## 1. Overview

The MentorBridge backend API is tested using **pytest** and Flask's test client.

The test suite covers:

- Authentication and registration APIs
- Admin dashboard, profile management, and feedback APIs
- Student and mentor profile APIs
- Matching APIs
- Scheduling and meeting management APIs
- Mentorship lifecycle APIs
- Chat APIs
- Goals management APIs
- MultiAPI integration workflows
- Full application lifecycle testing
- Application smoke testing

The tests verify successful requests, authentication and authorization, input validation, error handling, database operations, and expected API behaviour.

The test suite includes both individual API tests and integration workflows that exercise multiple application components together.

## 2. Testing Environment

| Component | Technology |
|---|---|
| Testing framework | pytest |
| Backend framework | Flask |
| Database | SQLite (temporary test database) |
| Authentication | JWT |
| HTTP testing | Flask test client |

The shared test fixtures and configuration are defined in `tests/conftest.py`.

Each test uses an isolated temporary SQLite database to avoid interference between test cases.

## 3. Running Tests

Run all backend tests from the `backend` directory:

```bash
python -m pytest -v
```

Run an individual test file:

```bash
python -m pytest tests/test_auth.py -v
python -m pytest tests/test_admin_metrics.py -v
python -m pytest tests/test_admin_profiles.py -v
python -m pytest tests/test_admin_feedback.py -v
python -m pytest tests/test_student_profiles.py -v
python -m pytest tests/test_mentor_profiles.py -v
python -m pytest tests/test_matching.py -v
python -m pytest tests/test_scheduling.py -v
python -m pytest tests/test_mentorship.py -v
python -m pytest tests/test_chat.py -v
python -m pytest tests/test_goals.py -v
python -m pytest tests/test_smoke.py -v
```

Run the MultiAPI integration workflows individually:

```bash
python -m pytest tests/test_multiapi_flows_1.py -v
python -m pytest tests/test_multiapi_flows_2.py -v
python -m pytest tests/test_multiapi_flows_3.py -v
python -m pytest tests/test_multiapi_flows_4.py -v
python -m pytest tests/test_multiapi_flows_4_1.py -v
python -m pytest tests/test_multiapi_flows_5.py -v
python -m pytest tests/test_multiapi_flows_6.py -v
python -m pytest tests/test_multiapi_flows_7.py -v
```

Run the full application lifecycle test:

```bash
python -m pytest tests/test_full_application_flow.py -v
```

## 4. Test File Structure

The backend test suite is organised as follows:

| Test file | Coverage |
|---|---|
| `tests/conftest.py` | Shared fixtures and test configuration |
| `tests/test_auth.py` | Authentication and registration APIs |
| `tests/test_admin_metrics.py` | Admin dashboard metrics |
| `tests/test_admin_profiles.py` | Admin student and mentor profile management |
| `tests/test_admin_feedback.py` | Admin feedback retrieval |
| `tests/test_student_profiles.py` | Student profile APIs |
| `tests/test_mentor_profiles.py` | Mentor profile APIs |
| `tests/test_matching.py` | Matching APIs |
| `tests/test_scheduling.py` | Scheduling and meeting management APIs |
| `tests/test_mentorship.py` | Mentorship lifecycle APIs |
| `tests/test_chat.py` | Chat APIs |
| `tests/test_goals.py` | Goals management APIs |
| `tests/test_smoke.py` | Application smoke test |
| `tests/test_multiapi_flows_1.py` | MF-01: Student registration and onboarding |
| `tests/test_multiapi_flows_2.py` | MF-02: Mentor registration and onboarding |
| `tests/test_multiapi_flows_3.py` | MF-03: Matching and assignment |
| `tests/test_multiapi_flows_4.py` | MF-04: Availability and meeting scheduling |
| `tests/test_multiapi_flows_4_1.py` | MF-04.1: Goals lifecycle |
| `tests/test_multiapi_flows_5.py` | MF-05: Chat workflow |
| `tests/test_multiapi_flows_6.py` | MF-06: Mentorship termination and feedback |
| `tests/test_multiapi_flows_7.py` | MF-07: Admin oversight and feedback |
| `tests/test_full_application_flow.py` | MF-08: Full application lifecycle |

## 5. API Test Coverage

### 5.1 Authentication APIs

Test file: `tests/test_auth.py`

The authentication test suite covers:

- Successful login
- Login with incorrect password
- Login with an unregistered email
- Missing email and password
- Email normalization
- Password case sensitivity
- Accessing the current user with a valid token
- Missing, invalid, malformed, and expired JWTs
- Successful student and mentor registration
- Missing registration fields
- Invalid user roles
- Password length validation
- Duplicate email registration

**Test count:** 20

### 5.2 Admin APIs

Test files:

- `tests/test_admin_metrics.py`
- `tests/test_admin_profiles.py`
- `tests/test_admin_feedback.py`

Admin tests cover the following endpoints:

| Endpoint | Tested behaviour |
|---|---|
| `GET /api/admin/metrics` | Dashboard metrics and empty database |
| `GET /api/admin/students` | Student profile retrieval |
| `GET /api/admin/mentors` | Mentor profile retrieval |
| `POST /api/admin/students/<profile_id>/decision` | Student approval and rejection |
| `POST /api/admin/mentors/<profile_id>/decision` | Mentor approval and rejection |
| `GET /api/admin/feedback` | Feedback retrieval and ordering |

Additional test cases verify:

- Successful admin authentication
- Missing authentication
- Invalid JWT
- Requests made using a non-admin token
- Invalid or missing decision values
- Nonexistent profile IDs
- Empty database responses

**Test count:** 35

### 5.3 Student Profile APIs

Test file: `tests/test_student_profiles.py`

Coverage includes:

- Successful profile creation
- Missing full name
- Missing or invalid goal
- Empty request body
- Missing authentication
- Updating an existing profile
- Whitespace-only name validation
- Requests made using a mentor account

**Test count:** 9

### 5.4 Mentor Profile APIs

Test file: `tests/test_mentor_profiles.py`

Coverage includes:

- Successful profile creation
- Missing full name
- Missing current status
- Missing expertise
- Invalid current status
- Empty request body
- Missing authentication
- Updating an existing profile
- Whitespace-only name validation
- Whitespace-only expertise validation
- Requests made using a student account

**Test count:** 11

### 5.5 Matching APIs

Test file: `tests/test_matching.py`

The test module covers:

- Mentor recommendations
- Student and mentor eligibility
- Matching and assignment
- Prevention of duplicate or invalid assignments
- Retrieval of the current match
- Authentication and role-based authorization
- Handling of missing profiles and unavailable mentors

**Test count:** 34

### 5.6 Scheduling and Meeting Management APIs

Test file: `tests/test_scheduling.py`

Coverage includes:

- Adding mentor availability
- Missing and invalid start times
- Invalid datetime values
- End time before or equal to start time
- UTC timestamp handling
- Retrieving mentor availability
- Chronological ordering and booked-slot status
- Student meeting requests
- Invalid, unavailable, or already-booked slots
- Retrieving meetings as a student or mentor
- Mentor acceptance and rejection of meeting requests
- Invalid meeting decisions
- Authentication and role-based authorization

**Test count:** 38

### 5.7 Mentorship APIs

Test file: `tests/test_mentorship.py`

Coverage includes:

- Mentor availability toggling
- Mentorship termination by students and mentors
- Termination of pending mentorships
- Handling of missing or already-ended mentorships
- Feedback submission by both participants
- Feedback validation, including rating boundaries
- Duplicate feedback prevention
- Authorization and participant validation
- Retrieval of ended mentorships
- Retrieval of feedback associated with ended mentorships

**Test count:** 37

### 5.8 Chat APIs

Test file: `tests/test_chat.py`

Coverage includes:

- Sending messages
- Message body validation
- Retrieving messages
- Empty chat handling
- Marking messages as delivered
- Marking messages as read
- Mentor and student access
- Authentication and authorization
- Handling unrelated users and nonexistent matches

**Test count:** 30

### 5.9 Goals APIs

Test file: `tests/test_goals.py`

Coverage includes:

- Listing goals
- Creating goals
- Goal title validation
- Due-date validation
- Goal completion and uncompletion
- Completion timestamp handling
- Deleting goals
- Handling nonexistent goals
- Preventing access to goals belonging to another match
- Authentication and role-based authorization

**Test count:** 37

### 5.10 Application Smoke Test

Test file: `tests/test_smoke.py`

Verifies that the application home page responds successfully.

**Test count:** 1

## 6. MultiAPI Integration Testing

The MultiAPI integration tests verify workflows that involve multiple API endpoints and application components.

Unlike isolated endpoint tests, these workflows exercise sequences of operations involving different user roles and application features.

| Workflow | Test file | Description |
|---|---|---|
| MF-01 | `tests/test_multiapi_flows_1.py` | Student registration and onboarding |
| MF-02 | `tests/test_multiapi_flows_2.py` | Mentor registration and onboarding |
| MF-03 | `tests/test_multiapi_flows_3.py` | Matching and assignment |
| MF-04 | `tests/test_multiapi_flows_4.py` | Availability and meeting scheduling |
| MF-04.1 | `tests/test_multiapi_flows_4_1.py` | Goals lifecycle |
| MF-05 | `tests/test_multiapi_flows_5.py` | Chat workflow |
| MF-06 | `tests/test_multiapi_flows_6.py` | Mentorship termination and feedback |
| MF-07 | `tests/test_multiapi_flows_7.py` | Admin oversight and feedback |

These workflows provide broader coverage of interactions between the application's APIs.

## 7. Full Application Lifecycle Testing

Test file: `tests/test_full_application_flow.py`

The MF-08 integration test exercises a complete application lifecycle using independently registered student and mentor accounts, along with an admin account.

The workflow covers the following phases:

1. Student, mentor, and admin registration/login
2. Student and mentor profile onboarding
3. Admin approval of profiles
4. Matching and assignment
5. Availability management and meeting scheduling
6. Goals creation, completion updates, and deletion
7. Chat functionality
8. Mentorship termination
9. Feedback submission
10. Admin oversight and feedback retrieval
11. Database state verification

The test verifies interactions across multiple application components and checks that the expected state changes are reflected in the database.

Run the test using:

```bash
python -m pytest tests/test_full_application_flow.py -v
```

## 8. Test Execution and Evidence

The complete backend test suite was executed using:

```bash
python -m pytest -v
```

### 8.1 Latest Test Execution

| Metric | Result |
|---|---:|
| Total tests collected | 261 |
| Tests passed | 261 |
| Tests failed | 0 |
| Execution time | 115.54 seconds |

**Result: 261 passed in 115.54s**

### 8.2 Test Distribution by Feature

The 261 tests are distributed across individual API test modules, MultiAPI integration workflows, and the full application lifecycle test.

| Test Category | Test Count |
|---|---:|
| Authentication | 20 |
| Admin APIs | 35 |
| Student Profile APIs | 9 |
| Mentor Profile APIs | 11 |
| Matching APIs | 34 |
| Scheduling APIs | 38 |
| Mentorship APIs | 37 |
| Chat APIs | 30 |
| Goals APIs | 37 |
| Application Smoke Test | 1 |
| MultiAPI Integration Workflows (MF-01 to MF-07) | 8 |
| Full Application Lifecycle (MF-08) | 1 |
| **Total** | **261** |

### 8.3 Test Execution Evidence

The verbose execution output provides:

- Individual test names
- Execution status for each test
- Failure details and assertion information
- A final summary of collected, passed, and failed tests

All 261 collected tests passed successfully in the latest full-suite execution.

Individual test files and integration workflows can also be executed separately to isolate failures and verify specific application functionality.
