# CSCI 341 Assignment 3: Research Conference and Paper Review Management System

Individual submission. Stack: **PostgreSQL**, **Python 3 + SQLAlchemy 2** (Part 2), **FastAPI** (Part 3, admin UI = Swagger at `/docs`).

## 1. Software versions
| Software | Version |
|---|---|
| PostgreSQL | 17 (local), managed PostgreSQL 16/17 in deployment |
| Python | 3.12 |
| SQLAlchemy | 2.0.36 |
| psycopg2-binary | 2.9.10 |
| FastAPI / Uvicorn / Pydantic | 0.115.6 / 0.32.1 / 2.10.3 |

## 2. Project layout
```
sql/schema.sql       tables, constraints, view accepted_paper_schedule
sql/seed.sql         fictional sample data
dump.sql             pg_dump plain-SQL export of schema + seed + view
db.py                engine (reads DATABASE_URL) + helper to run .sql files
init_db.py           drops/creates schema and loads seed data (restores the initial dataset)
part2_queries.py     Part 2, tasks 1-8 (prints SQL, parameters, results)
part2_output.txt     captured output of part2_queries.py
app/main.py          Part 3 web application (FastAPI)
requirements.txt, Procfile, render.yaml
```

## 3. Setup, restoration and running
```bash
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
createdb -U postgres conference_db
copy .env.example .env            # then put your password into DATABASE_URL
```
`DATABASE_URL` format: `postgresql+psycopg2://USER:PASSWORD@HOST:5432/conference_db`.

**Restoring the initial dataset** (any of these):
* `python init_db.py`: drops and recreates all tables and the view, then loads the seed data.
* `python part2_queries.py`: tasks 1 and 2 do the same, then all mutations are rolled back.
* `psql -U postgres -d conference_db -f dump.sql`: restore from the pg_dump export.

**Part 2:** `python part2_queries.py > part2_output.txt`

**Part 3 (local):** `uvicorn app.main:app --reload`, then open http://127.0.0.1:8000/docs

**Creating the dump:** `pg_dump -U postgres --no-owner --no-privileges -f dump.sql conference_db`

## 4. Schema, keys and references
Follows the Appendix A reference schema. PK = primary key, FK = foreign key.

| Table | PK | FKs (on delete) | Other constraints |
|---|---|---|---|
| app_user | user_id | none | email UNIQUE; all columns NOT NULL |
| author | author_id | author_id -> app_user (CASCADE) | orcid UNIQUE, optional |
| author_research_area | (author_id, area_label) | -> author (CASCADE) | none |
| reviewer | reviewer_id | reviewer_id -> app_user (CASCADE) | CHECK years_experience >= 0 |
| reviewer_expertise | (reviewer_id, area_label) | -> reviewer (CASCADE) | none |
| conference | conference_id | none | acronym UNIQUE; CHECK end_date >= start_date |
| conference_host | (conference_id, host_name) | -> conference (CASCADE) | none |
| conference_reviewer (pool) | (conference_id, reviewer_id) | -> conference (CASCADE), -> reviewer (CASCADE) | none |
| track | track_id | conference_id -> conference (CASCADE); coordinator_id -> reviewer (RESTRICT) | UNIQUE (conference_id, name) |
| conference_session | session_id | conference_id -> conference (CASCADE); chair_id -> reviewer (RESTRICT) | CHECK end_time > start_time |
| paper | paper_id | track_id -> track (RESTRICT); session_id -> conference_session (SET NULL), nullable | CHECK status in {submitted, under review, accepted, rejected, withdrawn} |
| paper_keyword | (paper_id, keyword) | -> paper (CASCADE) | none |
| paper_author | (paper_id, author_id) | -> paper (CASCADE); -> author (RESTRICT) | UNIQUE (paper_id, author_position); CHECK author_position > 0; partial unique index: <= 1 corresponding author per paper |
| paper_version | (paper_id, version_no) | -> paper (**CASCADE**) | CHECK version_no > 0; gaps allowed; max version_no = current version |
| review | review_id | paper_id -> paper (CASCADE); reviewer_id -> reviewer (RESTRICT) | UNIQUE (paper_id, reviewer_id); CHECK overall_score 1-5; CHECK recommendation in {accept, reject}; only completed reviews, so all non-optional columns are NOT NULL |

View `accepted_paper_schedule`: one row per paper with a non-NULL `session_id`.

Deletion policy: deleting a paper removes its authorship, keywords, versions and reviews. Deleting a conference removes its hosts, pool, tracks and sessions, but **never users or reviewers**. Note that it is rejected while its tracks still have papers (track -> paper is RESTRICT). Deleting a user removes the author/reviewer profiles, but it is rejected while the user is referenced as a paper author, review author, coordinator or chair. Deleting a session unassigns its papers.

## 5. Required application checks (both enforced in `app/main.py`)
1. **No self-review.** `check_no_self_review` runs on `POST/PUT /reviews`. `check_authors_not_reviewers` runs on `PUT /papers/{id}` when the author list changes: a user who already reviewed the paper cannot become one of its authors.
2. **Session assignment.** `check_session_assignment` checks that a scheduled paper is `accepted` and that its track's conference equals the session's conference. It runs on `POST/PUT /papers`, `PATCH /papers/{id}/session` and `PATCH /papers/{id}/status` (the status of a scheduled paper cannot change away from accepted). `PUT /sessions/{id}` rejects changing a session's conference while it holds papers of another conference. Tracks are read-only in the web app.

Every change runs in one transaction (`engine.begin()`). On any error the transaction is rolled back and a JSON `{"error": ...}` is returned (400 for check failures, 404 for not found, 409 for DB constraint violations).

## 6. Other business rules
All hold in the seed data.

| Rule | Enforced? |
|---|---|
| Every user has an author role, a reviewer role or both | **App** (POST/PUT /users) |
| Exactly one corresponding author per paper | **DB** (<= 1, partial unique index) + **App** (exactly 1) |
| Paper has >= 1 author | **App** |
| Paper has >= 1 version | **App** (on create; the last version cannot be deleted) |
| Reviewer of a paper belongs to the conference's reviewer pool | **App** (reviews) |
| Session chair belongs to the conference's reviewer pool | **App** (sessions) |
| Track coordinator belongs to the conference's reviewer pool | Seed data only (tracks are read-only) |
| Conference has >= 1 host; author/reviewer has >= 1 research/expertise label | Seed data only |
| Review date / submission date within conference deadlines | Not enforced (documented assumption) |

## 7. Design assumptions
* Author and reviewer are role subtypes of app_user and share its primary key.
* Multivalued attributes (research areas, expertise, hosts, keywords) are stored in separate relations.
* Only completed reviews are stored, so a review row implies submission.
* A paper is assigned to at most one session through the nullable `paper.session_id`.
* The current version is `MAX(version_no)`; it is not stored. Paper 1 has versions 1, 2 and 4 to show a gap.
* `research_area` of a track is a single label.

## 8. Seed data highlights and query parameter values
* 12 users: author-only (2, 6, 9, 11), reviewer-only (3, 4, 7, 10, 12), both roles (1, 5, 8). Reviewers 7 and 8 have no reviews.
* 3 conferences: ADBC 2026 (Astana), EDSS 2026 (Berlin), CAIS 2027 (Almaty, no papers). Empty tracks: 3 and 6.
* 12 papers covering all 5 statuses. Accepted papers with a session: 1, 7, 10. Accepted papers without a session: 2, 11.
* Amina (user 2) is the corresponding author of withdrawn papers 5 and 6. She co-authors withdrawn paper 12 but is not its corresponding author, so paper 12 is kept in 4.1.
* Sessions: 1 (Astana, non-empty), 2 (Astana, **empty**, deleted in 4.2), 3 (Berlin, non-empty), 4 (Berlin, empty, kept).
* 16 versions, 15 reviews. Review counts per reviewer: 5, 3, 3, 2, 1, 1, 0, 0. The average is 1.875, so 6.4 returns reviewers 3, 4, 10 and 12.

| Task | Parameter values |
|---|---|
| 3.1 | email = `arman.armanov@example.com`, phone = `+77773414141` |
| 3.2 | city = `Astana` (+7 days), others +3 days |
| 4.1 | email = `amina.aminova@example.com` |
| 4.2 | city = `Astana` |
| 5.2 | pattern = `%machine learning%` with ILIKE |
| 5.3 | paper_id = 1 |
| 5.4 | conference_id = 1, area = `Databases`, min years = 3 (expected: reviewers 1, 3, 4; 7 excluded for experience, 10 for expertise) |

## 9. Web application (Part 3)
URL: see `links.txt`. No login is needed. Open `/docs` and use *Try it out* on any endpoint.

* `/users`: CRUD, with author profile (ORCID, research areas) and reviewer profile (experience, expertise) in the same request body.
* `/papers`: CRUD, with authors, keywords and versions in the same body. Also `POST /papers/{id}/versions`, `PATCH /papers/{id}/session` and `PATCH /papers/{id}/status`.
* `/reviews`, `/sessions`: CRUD.
* Read-only: `/conferences`, `/tracks`, `/reviewers`, `/schedule` (the view).

Demo of the checks:
* Self-review: `POST /reviews` with `paper_id=7, reviewer_id=1`. Arman is the second author of paper 7, so the request is rejected.
* Self-review through a change of authors: `PUT /papers/3` that adds author 1 (Arman). Arman already reviewed paper 3 (review 7), so it is rejected.
* Invalid session: `PATCH /papers/2/session` with `{"session_id": 3}`. Paper 2 is in conference 1 and session 3 is in conference 2, so it is rejected. `PATCH /papers/8/session` with `{"session_id": 3}` is also rejected because paper 8 is not accepted.
* Valid assignment: `PATCH /papers/11/session` with `{"session_id": 3}`.

Deployment: Render (free web service), with `DATABASE_URL` pointing to a persistent Neon PostgreSQL database that was initialised with `python init_db.py`.
