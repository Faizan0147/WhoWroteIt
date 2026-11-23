# WhoWroteIt backend: complete integration guide for building the frontend

This file describes **exactly** how the WhoWroteIt backend behaves, so a frontend can be built against it without
guessing. Every endpoint, field, status code, error code and example below was taken from the backend code and
the generated contract `docs/api/openapi.json`, and the JSON examples are **real responses captured from the
running API** (tokens and long code shortened). If anything here ever disagrees with `docs/api/openapi.json`,
the openapi file wins: it is generated from the code and a test fails if it is out of date.

---

## 0. Read this first: the rules that must never be broken

1. **Students never see analysis results.** No verdict, confidence, function list, feature, plagiarism score or
   "Human/AI" label may appear on any student screen. The API does not give them to students: the student-facing
   endpoints only return `state: "Processing" | "Complete"`, and the result endpoints return **403** to students.
   A student's "result" is only: *"File accepted"*, then *"Processing"*, then *"Analysis complete. Your instructor
   will review the results."*
2. **The upload response is NOT a result.** `POST /assignments/{id}/submissions` returns **202 Accepted** with
   `submission_id`, `filename`, `state: "Processing"` and a `message`. Analysis starts *after* this reply.
   Never read `aggregate_verdict`, `functions`, `confidence` etc. from it; they are not in it.
3. **Never invent a value for missing data.** If a field is `null` or missing, show "—" or a processing state.
   **Never default a verdict to "Human"** (or anything else), never default confidence to 0%. A made-up verdict
   about a student's work is the worst bug this app can have.
4. **No mock / demo / "sample scan" fallback.** If the API call fails, show the error from the response body.
   Do not silently show fake data.
5. **Poll status at most every 2 seconds** and stop when `state === "Complete"`. The API allows **50 requests
   per minute per user**; faster polling gets **429** (we hit this ourselves while testing at 0.5 s).
6. **Every error has the same body**: `{"error": {"code": "SOME_CODE", "message": "Text for people"}}`.
   Branch on `error.code`, show `error.message` to the user.
7. **All endpoints except `/auth/register`, `/auth/login`, `/health` and `/` need**
   `Authorization: Bearer <access_token>`. On **401** from any endpoint: clear the token, go to the login page.
8. **Respect roles in the UI** (section 3), but never rely on hiding buttons for security: the backend enforces
   everything, so handle 403/404 gracefully anyway.
9. **Someone else's data answers 404, not 403.** An instructor opening another instructor's assignment or
   submission gets `404 NOT_FOUND`, exactly like a missing ID. Show "Not found", don't assume a server bug.
10. Use the exact enum strings: `"AI_Generated"` (not "AI" or "AI-generated"), `"Needs_Review"`, `"Human"`,
    statuses `"Pending" | "Processed" | "Needs_Review" | "Reviewed"`, roles `"Student" | "Instructor" | "Admin"`.

---

## 1. Connecting to the backend

| Item | Value |
|---|---|
| Backend URL (development) | `http://127.0.0.1:8000` (start with `python -m uvicorn app.main:app --reload` from `Backend/`, or `docker compose up`) |
| API prefix | **`/api/v1`** for everything except `/health` and `/` |
| Interactive docs | `http://127.0.0.1:8000/docs` |
| Contract file | `docs/api/openapi.json` (source of truth) |
| Request bodies | JSON (`Content-Type: application/json`), except the upload which is `multipart/form-data` |
| CORS | **Not enabled in the backend.** In development use the Vite proxy below and call **relative** URLs |

### Vite dev proxy (required, otherwise the browser blocks calls with a CORS error)
```js
// Frontend/vite.config.js
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
```
Then call `fetch('/api/v1/auth/login', ...)`, **not** `http://127.0.0.1:8000/api/v1/...`.
Keep the base path in one place (e.g. `const API = import.meta.env.VITE_API_URL ?? '/api/v1'`) so a deployed
build can point at a real URL later (deployment will also need CORS middleware on the backend).

### Health check
`GET /health` → `200 {"status": "ok", "database": "connected"}`. Useful for a "backend is down" banner.

---

## 2. Conventions that apply to every endpoint

### Data formats
- **IDs** are integers.
- **Timestamps** in responses are ISO 8601 **with a time-zone offset**, e.g. `"2026-11-23T16:43:05.549336+05:00"`.
  Parse with `new Date(value)`; display in local time.
- **Sending a due date**: must include a time zone, e.g. `"2026-12-15T23:59:00+05:00"` or a UTC `...Z` string.
  `new Date(localInput).toISOString()` is correct. A value without a zone (`"2026-12-01T10:00:00"`) gets 422.
- **Confidence** (`aggregate_confidence`, `confidence_score`) is **0.0 to 1.0**. Show as a percentage:
  `Math.round(x * 100) + '%'`. It can be `null` (show "—").
- **Plagiarism scores** (`plagiarism_score`, `similarity_score`, `function_similarity`) are **0 to 100** already.
  Do not multiply by 100. Can be `null` (show "—").

### Errors
Every non-2xx response (except 204) has this body:
```json
{"error": {"code": "TITLE_TAKEN", "message": "You already have an assignment with this title."}}
```
| HTTP | Meaning | What the UI should do |
|---|---|---|
| 400 | Input rejected by a business rule (e.g. bad upload file) | Show `message` next to the form |
| 401 | Not logged in, token invalid/expired, or wrong password at login | On login form: show `message`. Anywhere else: clear token, redirect to login |
| 403 | Logged in, but this role may not do this; or account locked/inactive at login | Show `message`; hide that action for this role |
| 404 | Not found **or not yours** | Show "Not found" |
| 409 | Conflicts with existing data/state | Show `message` |
| 413 | File too large | Show `message` |
| 422 | Validation failed | `code: "VALIDATION_ERROR"`, `message: "Invalid request: field1, field2"` (field names, never values). Other 422 codes have their own message (see below) |
| 429 | Rate limit | Wait `Retry-After` seconds (header) then retry; slow down polling |
| 500 | Unexpected server error | `{"error": {"code": "INTERNAL_ERROR", "message": "Something went wrong. Please try again."}}` |

**All error codes the API can return:**
`UNAUTHENTICATED`, `INVALID_TOKEN`, `INVALID_CREDENTIALS`, `ACCOUNT_LOCKED`, `ACCOUNT_INACTIVE`,
`USERNAME_TAKEN`, `EMAIL_TAKEN`, `INVALID_EMAIL_DOMAIN`, `VALIDATION_ERROR`, `FORBIDDEN`, `NOT_FOUND`,
`USER_NOT_FOUND`, `CANNOT_CHANGE_OWN_ACCOUNT`, `TITLE_TAKEN`, `DUE_DATE_IN_PAST`, `HAS_SUBMISSIONS`,
`NOT_PYTHON_FILE`, `EMPTY_FILE`, `NOT_UTF8`, `SYNTAX_ERROR`, `FILE_TOO_LARGE`, `DUPLICATE_SUBMISSION`,
`NOT_PROCESSED`, `INVALID_DATE_RANGE`, `TOO_MANY_REQUESTS`, `METHOD_NOT_ALLOWED`, `INTERNAL_ERROR`.
Generic fallbacks (no current endpoint produces them, but treat them like their status): `BAD_REQUEST` (400),
`CONFLICT` (409), `NOT_IMPLEMENTED` (501). Unknown codes: fall back to the HTTP status and show `message`.

### Rate limit
50 requests per minute **per logged-in user** (per IP when not logged in). Over the limit:
`429 {"error": {"code": "TOO_MANY_REQUESTS", "message": "Too many requests. The limit is 50 requests per minute."}}`
with header `Retry-After: <seconds>`. Do not refetch lists in tight loops; do not poll faster than every 2 s.

---

## 3. Roles: what each role can do and which screens it gets

| Action | Student | Instructor | Admin |
|---|---|---|---|
| Register (always creates a Student) | yes | – | – |
| List / open assignments | all | **own only** | all |
| Create / edit / delete assignment | 403 | own only | 403 |
| Upload a file | yes | 403 | 403 |
| My submissions (state only) | yes | 403 | 403 |
| Poll a submission's status | own only | own assignment's | yes |
| Review queue, submission detail, function detail | 403 | own assignment's | read-only |
| Override / escalate | 403 | own assignment's | 403 |
| Review audit trail | 403 | own assignment's | yes |
| Analytics report | 403 | own assignments | all |
| User management | 403 | 403 | yes |

Decide the dashboard from `user.role` returned by login or `GET /auth/me`.

### Screens per role
- **Student**: Login/Register · Upload (choose assignment, choose `.py`, upload, then processing → complete) ·
  History (`GET /me/submissions`). **No result screens.**
- **Instructor**: Login · My assignments (list/create/edit/delete) · Review queue per assignment · Submission
  detail (file verdict, source, per-function verdicts, plagiarism matches, override/escalate, audit trail) ·
  Function detail (snippet, 12 features, verdict, matches) · Analytics.
- **Admin**: Login · Users (list, create, change role, deactivate) · Analytics (all) · may *read* any queue /
  submission / function (via `GET /assignments` to get IDs), but must not see override/escalate/create buttons.

---

## 4. Authentication

### Register: `POST /api/v1/auth/register` (no token)
Creates a **Student** (a `role` in the body is ignored). Rules: `username` 3–50 chars of `A–Z a–z 0–9 . _ -`,
unique ignoring case; `email` must be an **`@neduet.edu.pk`** address (subdomains allowed), unique ignoring
case, stored lowercased; `password` 8–128 chars.
```json
// request
{"username": "cs086", "email": "cs086@neduet.edu.pk", "password": "Sample!pass1"}
// 201
{"user_id": 3, "username": "cs086", "email": "cs086@neduet.edu.pk", "role": "Student"}
```
Errors: `409 USERNAME_TAKEN` ("This username is already registered."), `409 EMAIL_TAKEN`,
`422 INVALID_EMAIL_DOMAIN` ("Use your institutional e-mail (neduet.edu.pk)."),
`422 VALIDATION_ERROR` ("Invalid request: email, password, username"). Registration does **not** log in; call
login afterwards (or send the user to the login page).

### Login: `POST /api/v1/auth/login` (no token)
```json
// request
{"username": "cs086", "password": "Sample!pass1"}
// 200
{"access_token": "eyJhbGciOiJIUzI1NiIs...", "token_type": "bearer", "expires_in": 28800,
 "user": {"user_id": 3, "username": "cs086", "email": "cs086@neduet.edu.pk", "role": "Student"}}
```
- `expires_in` is in **seconds** (28800 = 8 hours). Store the token and its expiry; after expiry any call
  returns 401 `INVALID_TOKEN` → back to login.
- Username matching ignores case.
- Errors:
  - `401 INVALID_CREDENTIALS` "Incorrect username or password." (same for unknown user and wrong password, on purpose)
  - `403 ACCOUNT_LOCKED` "Too many failed logins. This account is locked; try again in 30 seconds."
    (5 wrong passwords in a row lock for 30 seconds; the message counts the time down; even the right password is
    refused while locked)
  - `403 ACCOUNT_INACTIVE` "This account has been deactivated. Contact an administrator."
- There is **no logout endpoint**: logging out = delete the stored token client-side.

### Using the token
Send on every protected call: `Authorization: Bearer <access_token>`.
- Missing token → `401 UNAUTHENTICATED` "Please log in."
- Bad/expired token, or the account was deactivated → `401 INVALID_TOKEN` "Your session is invalid or has expired. Please log in again."
- The backend reloads the user on every request, so a role change by an admin applies immediately; refetch
  `/auth/me` when you get an unexpected 403.

### Current user: `GET /api/v1/auth/me`
`200 {"user_id": 3, "username": "cs086", "email": "cs086@neduet.edu.pk", "role": "Student"}`.
Call on app start (if a token is stored) to restore the session and pick the dashboard.

---

## 5. Assignments

`AssignmentOut`:
```json
{"assignment_id": 1, "instructor_id": 1, "title": "Sorting & Recursion Lab",
 "description": "Implement merge sort and binary search.", "due_date": "2026-12-15T23:59:00+05:00"}
```
`description` and `due_date` can be `null`.

| Endpoint | Who | Notes |
|---|---|---|
| `GET /api/v1/assignments` | all roles | Students & admins: all assignments; instructors: own only. Sorted soonest due first, undated last. Returns an array |
| `POST /api/v1/assignments` | Instructor | Body `{"title", "description"?, "due_date"?}` → `201 AssignmentOut`. Title 1–150 chars, trimmed, not blank |
| `GET /api/v1/assignments/{id}` | all roles | 404 if missing or another instructor's |
| `PATCH /api/v1/assignments/{id}` | owner Instructor | Send only fields to change. `null` clears `description`/`due_date`; `title` cannot be null/blank → `200 AssignmentOut` |
| `DELETE /api/v1/assignments/{id}` | owner Instructor | `204` (no body). `409 HAS_SUBMISSIONS` once anyone has submitted |

Errors: `409 TITLE_TAKEN` "You already have an assignment with this title." (same instructor, any case);
`422 DUE_DATE_IN_PAST` "The due date is in the past." (create only; edit may set a past date to close it);
`403 FORBIDDEN` for students/admins writing; `404 NOT_FOUND` "Assignment not found.".
Uploads **after** the due date are still accepted; do not block them in the UI (you may show "late").

---

## 6. Uploading and the submission lifecycle (student side)

### The lifecycle
```
upload ──400/409/413 (rejected, nothing stored)
   │
   └─202 Accepted ──► Pending ──(analysis, ~2–5 s)──► Processed | Needs_Review ──(instructor override)──► Reviewed
                     student sees "Processing"          student sees "Complete"         student still sees "Complete"
```
`state` (student-safe): `"Processing"` while status is `Pending`; `"Complete"` for everything else.
`status` (staff only): `Pending | Processed | Needs_Review | Reviewed`.

### Upload: `POST /api/v1/assignments/{assignment_id}/submissions` (Student)
`multipart/form-data` with **one field named `file`**. Do **not** set `Content-Type` yourself when sending
`FormData` (the browser adds the boundary).
```js
const form = new FormData()
form.append('file', fileInput.files[0])           // field name must be "file"
const res = await fetch(`/api/v1/assignments/${assignmentId}/submissions`, {
  method: 'POST', headers: { Authorization: `Bearer ${token}` }, body: form,
})
```
**202 Accepted** (this is the ONLY thing returned; it is not a result):
```json
{"submission_id": 1, "assignment_id": 1, "filename": "lab3.py",
 "upload_timestamp": "2026-11-23T16:43:05.549336+05:00",
 "state": "Processing", "message": "File accepted. Analysis has started."}
```
Rejections (file is not stored, nothing to poll):
| Status / code | Message (real) |
|---|---|
| `400 NOT_PYTHON_FILE` | "Only Python source files (.py) can be uploaded." |
| `400 EMPTY_FILE` | "The file is empty." |
| `400 NOT_UTF8` | "The file is not valid UTF-8 text. Save it as UTF-8 and upload again." / "The file is not a text file (it contains binary data)." |
| `400 SYNTAX_ERROR` | "Syntax error on line 1: invalid syntax." (line number varies) |
| `413 FILE_TOO_LARGE` | "The file is too large. The limit is 5 MB." (limit set by admin, max 5 MB) |
| `409 DUPLICATE_SUBMISSION` | "You have already submitted this exact file for this assignment." (same bytes; a changed file is a new submission) |
| `404 NOT_FOUND` | "Assignment not found." |
| `403 FORBIDDEN` | instructor/admin trying to upload |

Client-side pre-checks are fine for UX (`.py` extension, ≤ 5 MB, not empty) but the server decides.

### Poll status: `GET /api/v1/submissions/{submission_id}/status`
Student view:
```json
{"submission_id": 1, "state": "Processing", "status": null, "message": "Analysis is in progress."}
{"submission_id": 1, "state": "Complete",   "status": null, "message": "Analysis is complete. Your instructor will review the results."}
```
Instructor/admin view of the same: `"status": "Processed"` (or `Needs_Review` / `Reviewed` / `Pending`).
Another student's id → `404 NOT_FOUND` "Submission not found.".

**Correct polling (copy this logic):**
```js
async function waitUntilComplete(submissionId, { signal, onUpdate }) {
  while (!signal?.aborted) {
    const res = await api(`/submissions/${submissionId}/status`)        // see section 10 client
    onUpdate(res)                                                       // show res.message
    if (res.state === 'Complete') return res
    await new Promise(r => setTimeout(r, 2000))                         // never faster than 2 s
  }
}
// The api() helper must handle 429 by waiting Retry-After seconds, and 401 by logging out.
// Abort the loop (AbortController) when the component unmounts.
```

### Student history: `GET /api/v1/me/submissions` (Student)
Newest first, state only:
```json
[{"submission_id": 1, "assignment_id": 1, "assignment_title": "Sorting & Recursion Lab",
  "filename": "lab3.py", "upload_timestamp": "2026-11-23T16:43:05.549336+05:00", "state": "Complete"}]
```

### What the student Upload page must show (and must not)
Show: assignment selector (`GET /assignments`), file picker, Upload button, then the 202 `message`, then
"Processing…" with the polled `message`, then the Complete message. Show upload errors from `error.message`.
Must not show: any verdict, "Human/AI", confidence, function count, plagiarism, feature values.

---

## 7. Instructor results

### Review queue: `GET /api/v1/assignments/{assignment_id}/submissions` (owner Instructor, Admin)
Query params: `verdict` (`Human|AI_Generated|Needs_Review`), `status` (`Pending|Processed|Needs_Review|Reviewed`),
`all` (boolean, default `false`), `limit` (1–200, default 50), `offset` (≥0, default 0).
- By default **one row per student = their latest upload**; `upload_count` tells how many files they sent.
  `all=true` lists every upload.
- **Already sorted by risk** (most flagged functions, highest plagiarism, most Needs_Review functions, oldest
  upload; `Pending` last). **Do not re-sort client-side** by default.
- `total` = number of matching rows ignoring limit/offset (use for pagination).
```json
{"items": [
  {"submission_id": 1, "student_id": 3, "student_username": "cs086", "filename": "lab3.py",
   "upload_timestamp": "2026-11-23T16:43:05.549336+05:00", "status": "Processed",
   "aggregate_verdict": "AI_Generated", "aggregate_confidence": 0.841, "plagiarism_score": 100.0,
   "flagged_function_count": 1, "needs_review_function_count": 0, "is_escalated": false, "upload_count": 1},
  {"submission_id": 2, "student_id": 4, "student_username": "cs051", "filename": "my_lab.py",
   "upload_timestamp": "2026-11-23T16:44:18.043382+05:00", "status": "Needs_Review",
   "aggregate_verdict": "Needs_Review", "aggregate_confidence": 0.747, "plagiarism_score": 100.0,
   "flagged_function_count": 0, "needs_review_function_count": 1, "is_escalated": false, "upload_count": 1}],
 "total": 2}
```
While a row is `Pending`, `aggregate_verdict`, `aggregate_confidence` and `plagiarism_score` are `null`:
show "Processing", not a verdict. Show `is_escalated` as a badge.

### Submission detail: `GET /api/v1/submissions/{submission_id}` (owner Instructor, Admin; Student → 403)
```json
{"submission_id": 2, "assignment_id": 1, "student_id": 4, "student_username": "cs051",
 "filename": "my_lab.py", "upload_timestamp": "2026-11-23T16:44:18.043382+05:00",
 "status": "Needs_Review", "is_processing": false,
 "aggregate_verdict": "Needs_Review", "aggregate_confidence": 0.747, "plagiarism_score": 100.0,
 "is_escalated": false, "scoring_note": null,
 "source_code": "def merge_sort(arr):\n    if len(arr) <= 1:\n ...",
 "functions": [
   {"function_id": 3, "function_name": "merge_sort", "start_line": 1, "end_line": 10,
    "verdict": {"predicted_label": "AI_Generated", "confidence_score": 0.5617, "needs_review": true,
                "flagged": false, "model_version": "lr_tfidf_new_v1",
                "classified_at": "2026-11-23T16:44:18.059878+05:00"}},
   {"function_id": 4, "function_name": "binary_search", "start_line": 13, "end_line": 23,
    "verdict": {"predicted_label": "Human", "confidence_score": 0.9155, "needs_review": false,
                "flagged": false, "model_version": "lr_tfidf_new_v1", "classified_at": "..."}}],
 "similar_submissions": [
   {"other_submission_id": 1, "other_student_username": "cs086", "similarity_score": 100.0, "is_flagged": true,
    "matched_functions": [{"function_id": 3, "other_function_id": 1, "other_function_name": "merge_sort",
                           "function_similarity": 100.0}]}]}
```
How to present it:
- `is_processing: true` → show "Analysis in progress" and poll `/status` (2 s); verdict fields are `null`.
- **File verdict** = `aggregate_verdict` (`Human`, `AI_Generated`, `Needs_Review`), confidence = `aggregate_confidence`.
- `scoring_note` (string or null): when set (file had no functions) show it prominently, e.g.
  "No function definitions were found, so function-level scoring was not possible. Review the file manually."
- **Highlight** functions where `verdict.flagged === true` (AI and confident). Show `needs_review === true`
  as "Needs review" (uncertain), **not** as AI. Use `start_line`/`end_line` to highlight lines in `source_code`.
- `verdict` can be `null` (show "—").
- `similar_submissions`: plagiarism pairs with `is_flagged` (≥ threshold, default 70). `function_id` in
  `matched_functions` is the function **in this submission**; `other_function_id` is in the other one.
- `is_escalated`: show a badge.

Meaning of labels (for tooltips):
- `flagged` = model says AI **and** confidence ≥ threshold (default 0.60) → counts against the file.
- `needs_review` = confidence below the threshold → uncertain, a person must decide.
- File `AI_Generated` if any function is flagged; else `Needs_Review` if any function needs review; else `Human`.
- File confidence = average of function confidences weighted by function length.

### Function detail: `GET /api/v1/functions/{function_id}` (owner Instructor, Admin; Student → 403)
```json
{"function_id": 3, "submission_id": 2, "function_name": "merge_sort", "start_line": 1, "end_line": 10,
 "source_snippet": "def merge_sort(arr):\n    if len(arr) <= 1:\n        return arr\n ...",
 "features": {"identifier_avg_length": 3.037037037037037, "naming_convention_ratio": 1.0,
              "comment_density": 0.0, "docstring_present": false, "avg_line_length": 25.0,
              "empty_line_ratio": 0.0, "ast_depth_avg": 3.5068, "ast_depth_max": 7,
              "branching_factor": 2.1176, "nesting_depth_max": 1, "decision_points": 4,
              "params_per_function": 1},
 "verdict": {"predicted_label": "AI_Generated", "confidence_score": 0.5617, "needs_review": true,
             "flagged": false, "model_version": "lr_tfidf_new_v1", "classified_at": "..."},
 "matches": [{"function_id": 3, "other_function_id": 1, "other_function_name": "merge_sort",
              "function_similarity": 100.0}]}
```
`features` or `verdict` may be `null`. Feature meanings (for the explainability panel tooltips):
| Feature | Meaning |
|---|---|
| identifier_avg_length | Average length of names used |
| naming_convention_ratio | Share (0–1) of names following PEP 8 (snake_case, UPPER_CASE constants, PascalCase classes) |
| comment_density | Lines with a `#` comment ÷ non-empty lines (0–1) |
| docstring_present | Function has a docstring |
| avg_line_length | Average length of non-empty lines (characters) |
| empty_line_ratio | Blank lines ÷ all lines (0–1) |
| ast_depth_avg / ast_depth_max | Average / deepest depth of the syntax tree |
| branching_factor | Average number of children per non-leaf syntax-tree node |
| nesting_depth_max | Deepest nesting of if/for/while/try |
| decision_points | Number of branching decisions |
| params_per_function | Number of parameters |

There is no "top contributing features" field yet; do not invent one.

---

## 8. Instructor review actions

### Override: `POST /api/v1/submissions/{submission_id}/override` (owner Instructor only)
Body: `{"new_verdict": "Human" | "AI_Generated" | "Needs_Review", "remark": "non-blank, max 2000"}` → `201`:
```json
{"action_id": 1, "submission_id": 1, "instructor_id": 1, "action_type": "Override",
 "original_verdict": "AI_Generated", "new_verdict": "Human",
 "remark": "Student explained the code in the viva.", "created_at": "2026-11-23T16:44:20.430615+05:00"}
```
Effect: the submission's `aggregate_verdict` becomes `new_verdict` and `status` becomes `Reviewed`. Can be
repeated (latest wins). `original_verdict` is always the **system's** verdict. After success, refetch the detail.

### Escalate: `POST /api/v1/submissions/{submission_id}/escalate` (owner Instructor only)
Body: `{"remark": "non-blank"}` → `201` with `action_type: "Escalate"`, `new_verdict: null`. Sets
`is_escalated: true`; verdict unchanged; can be repeated (each is recorded).

Errors for both: `422 VALIDATION_ERROR` "Invalid request: remark" (blank/missing remark), `409 NOT_PROCESSED`
"This submission is still being analysed. Try again shortly." (still Pending: disable the buttons while
`is_processing`), `403 FORBIDDEN` (admin/student), `404 NOT_FOUND`.

### Audit trail: `GET /api/v1/submissions/{submission_id}/review-actions` (owner Instructor, Admin)
Array of `ReviewActionOut` (same shape as above), **oldest first**. Empty array if none.

---

## 9. Analytics and admin

### Analytics: `GET /api/v1/analytics/report` (Instructor: own assignments; Admin: all; Student → 403)
Query (all optional): `assignment_id`, `date_from`, `date_to` (dates `YYYY-MM-DD`).
```json
{"total_submissions": 2,
 "verdict_counts": {"Human": 1, "AI_Generated": 0, "Needs_Review": 1, "Pending": 0},
 "flagged_for_review": 1, "escalated_count": 1, "plagiarism_flagged_count": 2,
 "average_plagiarism_score": 100.0, "is_empty": false, "message": ""}
```
Empty result: `"is_empty": true, "message": "No submissions found for the selected assignment or period."` →
show the message. `date_from` after `date_to` → `422 INVALID_DATE_RANGE`. Another instructor's
`assignment_id` → 404. Counts reflect instructor overrides.

### Users (Admin only; others → 403)
| Endpoint | Body | Response |
|---|---|---|
| `GET /api/v1/admin/users` | – | `AdminUser[]` ordered by id |
| `POST /api/v1/admin/users` | `{"username", "email", "password", "role"}` | `201 AdminUser` |
| `PATCH /api/v1/admin/users/{user_id}/role` | `{"role": "Student" \| "Instructor" \| "Admin"}` | `200 AdminUser` |
| `POST /api/v1/admin/users/{user_id}/deactivate` | – | `200 AdminUser` (`is_active: false`) |

`AdminUser`: `{"user_id": 1, "username": "dr.ahmed", "email": "dr.ahmed@neduet.edu.pk", "role": "Instructor",
"is_active": true, "created_at": "2026-11-23T16:43:04.564729+05:00"}`.
Rules/errors: same username/email rules as registration, **e-mail must be `@neduet.edu.pk`**
(`422 INVALID_EMAIL_DOMAIN`), `409 USERNAME_TAKEN` / `EMAIL_TAKEN`; `404 USER_NOT_FOUND`;
`409 CANNOT_CHANGE_OWN_ACCOUNT` (an admin cannot change their own role or deactivate themselves: hide those
buttons on the admin's own row). There is **no reactivate endpoint**; don't show a "reactivate" button.

---

## 10. TypeScript types (exact, from the contract)

```ts
export type Role = 'Student' | 'Instructor' | 'Admin'
export type Verdict = 'Human' | 'AI_Generated' | 'Needs_Review'
export type Label = 'Human' | 'AI_Generated'
export type SubmissionStatus = 'Pending' | 'Processed' | 'Needs_Review' | 'Reviewed'
export type StudentState = 'Processing' | 'Complete'
export type ISODateTime = string            // e.g. "2026-11-23T16:43:05.549336+05:00"

export interface ApiError { error: { code: string; message: string } }

export interface User { user_id: number; username: string; email: string; role: Role }
export interface TokenResponse { access_token: string; token_type: 'bearer'; expires_in: number; user: User }

export interface Assignment {
  assignment_id: number; instructor_id: number; title: string
  description: string | null; due_date: ISODateTime | null
}
export interface AssignmentCreate { title: string; description?: string | null; due_date?: ISODateTime | null }
export type AssignmentUpdate = Partial<AssignmentCreate>

export interface SubmissionAccepted {          // 202 from upload. NOT a result.
  submission_id: number; assignment_id: number; filename: string; upload_timestamp: ISODateTime
  state: StudentState; message: string
}
export interface SubmissionStatus_ {
  submission_id: number; state: StudentState
  status: SubmissionStatus | null              // always null for students
  message: string
}
export interface StudentSubmission {
  submission_id: number; assignment_id: number; assignment_title: string
  filename: string; upload_timestamp: ISODateTime; state: StudentState
}

export interface QueueItem {
  submission_id: number; student_id: number; student_username: string; filename: string
  upload_timestamp: ISODateTime; status: SubmissionStatus
  aggregate_verdict: Verdict | null; aggregate_confidence: number | null   // 0..1
  plagiarism_score: number | null                                          // 0..100
  flagged_function_count: number; needs_review_function_count: number
  is_escalated: boolean; upload_count: number
}
export interface QueuePage { items: QueueItem[]; total: number }

export interface FunctionVerdict {
  predicted_label: Label; confidence_score: number; needs_review: boolean; flagged: boolean
  model_version: string; classified_at: ISODateTime
}
export interface FunctionSummary {
  function_id: number; function_name: string; start_line: number; end_line: number
  verdict: FunctionVerdict | null
}
export interface MatchedFunction {
  function_id: number; other_function_id: number; other_function_name: string; function_similarity: number
}
export interface SimilarityPair {
  other_submission_id: number; other_student_username: string; similarity_score: number
  is_flagged: boolean; matched_functions: MatchedFunction[]
}
export interface SubmissionDetail {
  submission_id: number; assignment_id: number; student_id: number; student_username: string
  filename: string; upload_timestamp: ISODateTime; status: SubmissionStatus; is_processing: boolean
  aggregate_verdict: Verdict | null; aggregate_confidence: number | null; plagiarism_score: number | null
  is_escalated: boolean; scoring_note: string | null; source_code: string
  functions: FunctionSummary[]; similar_submissions: SimilarityPair[]
}
export interface FeatureValues {
  identifier_avg_length: number; naming_convention_ratio: number; comment_density: number
  docstring_present: boolean; avg_line_length: number; empty_line_ratio: number
  ast_depth_avg: number; ast_depth_max: number; branching_factor: number
  nesting_depth_max: number; decision_points: number; params_per_function: number
}
export interface FunctionDetail {
  function_id: number; submission_id: number; function_name: string; start_line: number; end_line: number
  source_snippet: string; features: FeatureValues | null; verdict: FunctionVerdict | null
  matches: MatchedFunction[]
}

export interface ReviewAction {
  action_id: number; submission_id: number; instructor_id: number; action_type: 'Override' | 'Escalate'
  original_verdict: Verdict; new_verdict: Verdict | null; remark: string; created_at: ISODateTime
}

export interface AnalyticsReport {
  total_submissions: number
  verdict_counts: { Human: number; AI_Generated: number; Needs_Review: number; Pending: number }
  flagged_for_review: number; escalated_count: number; plagiarism_flagged_count: number
  average_plagiarism_score: number | null; is_empty: boolean; message: string
}

export interface AdminUser {
  user_id: number; username: string; email: string; role: Role; is_active: boolean
  created_at: ISODateTime | null
}
```

---

## 11. A safe API client (use this pattern everywhere)

```js
// src/api.js
const BASE = import.meta.env.VITE_API_URL ?? '/api/v1'

export class ApiError extends Error {
  constructor(status, code, message) { super(message); this.status = status; this.code = code }
}

export function getToken() { return localStorage.getItem('token') }
export function setSession(tokenResponse) {
  localStorage.setItem('token', tokenResponse.access_token)
  localStorage.setItem('tokenExpiresAt', String(Date.now() + tokenResponse.expires_in * 1000))
}
export function clearSession() { localStorage.removeItem('token'); localStorage.removeItem('tokenExpiresAt') }

export async function api(path, { method = 'GET', body, form, signal, retry429 = true } = {}) {
  const headers = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  let payload
  if (form) payload = form                              // FormData: let the browser set Content-Type
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body) }

  const res = await fetch(BASE + path, { method, headers, body: payload, signal })

  if (res.status === 204) return null
  if (res.status === 429 && retry429) {
    const wait = Number(res.headers.get('Retry-After') ?? 5)
    await new Promise(r => setTimeout(r, wait * 1000))
    return api(path, { method, body, form, signal, retry429: false })
  }
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    const code = data?.error?.code ?? 'HTTP_ERROR'
    const message = data?.error?.message ?? 'Something went wrong. Please try again.'
    if (res.status === 401 && !path.startsWith('/auth/login')) {
      clearSession()
      window.location.assign('/login')                 // token missing/expired/invalid
    }
    throw new ApiError(res.status, code, message)
  }
  return data
}

// examples
export const login = (username, password) => api('/auth/login', { method: 'POST', body: { username, password } })
export const me = () => api('/auth/me')
export const listAssignments = () => api('/assignments')
export const uploadFile = (assignmentId, file) => {
  const form = new FormData(); form.append('file', file)
  return api(`/assignments/${assignmentId}/submissions`, { method: 'POST', form })   // returns SubmissionAccepted
}
export const submissionStatus = (id) => api(`/submissions/${id}/status`)
export const mySubmissions = () => api('/me/submissions')
export const queue = (assignmentId, params = {}) =>
  api(`/assignments/${assignmentId}/submissions?` + new URLSearchParams(params))
export const submissionDetail = (id) => api(`/submissions/${id}`)
export const functionDetail = (id) => api(`/functions/${id}`)
export const override = (id, new_verdict, remark) => api(`/submissions/${id}/override`, { method: 'POST', body: { new_verdict, remark } })
export const escalate = (id, remark) => api(`/submissions/${id}/escalate`, { method: 'POST', body: { remark } })
export const reviewActions = (id) => api(`/submissions/${id}/review-actions`)
export const analytics = (params = {}) => api('/analytics/report?' + new URLSearchParams(params))
```
Notes: only add query params that have values (don't send `verdict=undefined`). Display `err.message` from
`ApiError` in the UI.

---

## 12. Screen-by-screen integration checklist

| Screen | Calls | Must show | Must NOT show |
|---|---|---|---|
| Login | `POST /auth/login`, then route by `user.role` | `error.message` for 401/403 | which of username/password was wrong |
| Register | `POST /auth/register` | field errors, `INVALID_EMAIL_DOMAIN` message | a role selector |
| Student Upload | `GET /assignments`, `POST .../submissions`, poll `GET /submissions/{id}/status` | 202 message → Processing → Complete message; upload errors | **any verdict/confidence/functions/plagiarism**; mock data; "Human" default |
| Student History | `GET /me/submissions` | assignment title, filename, time, state | verdicts |
| Instructor Assignments | `GET/POST/PATCH/DELETE /assignments` | due date, edit/delete; `HAS_SUBMISSIONS`/`TITLE_TAKEN` messages | other instructors' assignments (API already filters) |
| Review Queue | `GET /assignments/{id}/submissions?...` | API order, filters, pagination via `total`, badges for escalated, "Processing" for Pending rows | client-side re-sorting by default |
| Submission Detail | `GET /submissions/{id}`, `GET .../review-actions` | file verdict + confidence, source with flagged lines highlighted, needs-review marked as uncertain, scoring_note, similar submissions, override/escalate forms | override/escalate buttons for Admin; buttons while `is_processing` |
| Function Detail | `GET /functions/{id}` | snippet, 12 features with tooltips, verdict, matches | invented "top features" |
| Analytics | `GET /analytics/report` | counts; `message` when `is_empty` | – |
| Admin Users | `GET/POST /admin/users`, `PATCH .../role`, `POST .../deactivate` | is_active, role; hide self-change buttons | a reactivate button (no endpoint) |

---

## 13. Things that do NOT exist yet (don't build UI that pretends they do)

- No endpoint to view/change thresholds (CONFIDENCE_THRESHOLD 0.60, PLAGIARISM_ALERT_THRESHOLD 70,
  MAX_FILE_SIZE 5 MB): show the defaults as text if needed, no settings form.
- No retrain-classifier / model-activation endpoints.
- No logout endpoint (client-side only), no refresh token, no password reset, no reactivate-user endpoint.
- No "top contributing features" in function detail.
- No CORS in the backend (use the Vite proxy in development).

---

## 14. Getting test accounts locally

- Students: use the Register page (needs an `@neduet.edu.pk` e-mail).
- Instructor/Admin: from `Backend/`,
  `python -m scripts.create_user --role Instructor --username dr.ahmed --email dr.ahmed@neduet.edu.pk`
  (or `--role Admin`); with Docker: `docker compose exec api python -m scripts.create_user ...`.
  Then admins can create more users from the Admin Users screen.
- An instructor must create an assignment before a student can upload.
- Analysis of a normal file finishes in about 2–5 seconds (the first one after the server starts takes a few
  seconds longer while the model loads).
