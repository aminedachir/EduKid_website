# Phase 5.3: inactive teachers and concurrent requests

## Rule
An inactive teacher never receives a new child or a new group, including when
deactivation runs at the same time as the write.

## Problems found
The checks read the teacher's status without a lock, then wrote later.

1. Assign or move a child: the teacher could be deactivated between check and write.
2. Create a group, or give a group (with its children) to another teacher: same gap.
3. Child assignment while the group changed teacher: the request checked the old
   teacher, and the child joined a group of another, possibly inactive, teacher.
4. A rename sent with the previous teacher id could hand the group back to that
   teacher after it had been moved and the teacher deactivated.

## Fix (backend/app/api/hospital_groups.py)
Each of these writes now repeats its checks inside its own transaction, on locked rows:

1. Lock the study group (existing groups only) and reload it.
2. Lock the teacher's user row, on condition that it is active.

The lock is an UPDATE that changes no value (`updated_at` is kept), because SQLite
ignores `SELECT ... FOR UPDATE`. Deactivation already updates the user row, so the
two operations run one after the other. `set_status`, authentication, RBAC, the
models, the migrations and the frontend are unchanged.

If the write commits first, it is valid and the deactivation follows it. Existing
members stay in the group, as before. If deactivation commits first, the write is
refused with the same codes as before (`teacher_inactive`, `invalid_teacher`).

The empty-group check for a level change also moved under the group lock.

## Regression tests (backend/tests/test_group_concurrency.py, 11 cases)
Real requests in two threads, paused at fixed points of the transaction, cover both
orderings for assign, create and reassign, plus problems 3 and 4.
All 11 fail on the previous code and pass now; 5 repeated runs on each database passed.

## Results
| Check | Result |
|---|---|
| Backend, SQLite | 452 passed |
| Backend, PostgreSQL 16 (UTF-8) | 448 passed, 4 skipped (SQLite-only upgrade tests) |
| Frontend build (`npm run build`) | passed; Vite warns that the JS bundle exceeds 500 kB |
| Browser tests (Playwright 1.63, Chromium) | 48 passed, 0 failed |

The suites were run in batches because of the time limit of the test environment.

## Limits
- The rule is enforced by the group API, not by a database constraint. Direct SQL
  or a future endpoint that assigns teachers or children must use the same locks.
- Simultaneous writes for the same teacher now wait for each other.
- SQLite locks the whole database for writes and waits 5 s by default (Python driver).
