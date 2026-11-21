# WhoWroteIt
A system for function-level code authorship analysis and AST-based plagiarism detection in Python programming.

Students upload a `.py` file; every function is classified as human-written or AI-generated with a confidence,
compared with other students' submissions for plagiarism, and summarised into a file verdict. Instructors
review a risk-sorted queue and make the final decision; the system never decides on its own.

| Folder | What it is |
|---|---|
| `Backend/` | FastAPI + PostgreSQL API (auth, assignments, uploads, analysis, results, review) |
| `Frontend/` | React + Vite web app |
| `ML/` | Parsing, feature extraction and plagiarism detection, used by the backend |
| `WhoWroteIt_ML_New/` | The trained classifier and its model file, used by the backend |
| `docs/` | ERD and schema (`docs/design/`), API contract (`docs/api/openapi.json`) |

## Running it

Pick one way. Both need a copy of the whole repository (the backend loads `ML/` and `WhoWroteIt_ML_New/`).

### Option A: Docker (database and API, no Python or PostgreSQL to install)

Needs [Docker Desktop](https://www.docker.com/products/docker-desktop/) (on Windows, with WSL 2), running.

1. Create `Backend/.env` with a JWT secret, the only setting you must supply:
   ```
   JWT_SECRET=<a long random string>
   ```
   Generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`, or type any 32+
   random characters. Edit the file in Notepad or VS Code (PowerShell `>>` writes UTF-16 and breaks it).
2. From the repository root:
   ```
   docker compose up --build
   ```
   The first build takes a few minutes (scikit-learn and pandas). The database is migrated automatically.
3. Open http://127.0.0.1:8000/docs. `http://127.0.0.1:8000/health` should say `"database":"connected"`.
4. Create the first admin or instructor (registration only creates students):
   ```
   docker compose exec api python -m scripts.create_user --role Admin --username admin --email admin@neduet.edu.pk
   ```

Useful commands: `docker compose logs -f api`, `docker compose down` (stop, keep data),
`docker compose down -v` (stop and **delete the database**). The container's PostgreSQL is on port **5433** of
your laptop (user and password `whowroteit`), so it does not clash with a PostgreSQL you installed yourself.

To run only the database in Docker and the API yourself (live reload while developing):
`docker compose up db`, then follow option B from step 3 with
`DATABASE_URL=postgresql+psycopg://whowroteit:whowroteit@localhost:5433/whowroteit`.

### Option B: on your machine

Needs Python **3.11 to 3.14** (64-bit) and PostgreSQL **14 or newer**.

1. Create two databases (pgAdmin or `psql -U postgres`):
   ```sql
   CREATE DATABASE whowroteit;
   CREATE DATABASE whowroteit_test;
   ```
   The test database is wiped on every test run; its name must end in `_test`.
2. Install the backend:
   ```
   cd Backend
   python -m venv venv
   venv\Scripts\activate          (macOS/Linux: source venv/bin/activate)
   pip install -r requirements.txt
   ```
   If PowerShell refuses to activate, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.
3. Copy `Backend/.env.example` to `Backend/.env` and fill in `DATABASE_URL`, `TEST_DATABASE_URL` and
   `JWT_SECRET`. A password containing `@`, `:` or `/` must be URL-encoded (`@` becomes `%40`).
4. Create the tables, then start the API:
   ```
   alembic upgrade head
   python -m uvicorn app.main:app --reload
   ```
5. Create the first admin or instructor:
   ```
   python -m scripts.create_user --role Admin --username admin --email admin@neduet.edu.pk
   ```
6. Optional: `pytest` runs the whole test suite.

After every `git pull`, run `pip install -r requirements.txt` and `alembic upgrade head` again
(with Docker: `docker compose up --build`).

### Frontend

Needs Node.js **20.19+ or 22.12+**.
```
cd Frontend
npm install
npm run dev
```
Opens at http://localhost:5173. The API runs on port 8000.

## Automated checks

GitHub Actions (`.github/workflows/backend.yml`) runs lint and the full backend test suite against PostgreSQL
on Python 3.11 and 3.13, and checks that the Docker image builds. For now it runs only when started by hand:
on GitHub open **Actions**, choose **Backend**, then **Run workflow** and pick a branch.
