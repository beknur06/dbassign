"""CSCI 341 Assignment 3 - Part 3 web application (FastAPI + SQLAlchemy + PostgreSQL).

Interactive admin interface = Swagger UI at /docs.
CRUD: users (with author/reviewer profiles), papers (with authors, keywords, versions),
reviews, sessions. Read-only lists: conferences, tracks, reviewers.

Application checks:
  1. No self-review (on review save and on change of paper authors).
  2. Session assignment: paper must be accepted, and paper's track and session must belong
     to the same conference (on assignment, paper status/track change, session conference change).
"""
import sys
from datetime import date, datetime, time
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

from db import get_engine

engine = get_engine()
app = FastAPI(
    title="Conference & Paper Review Management (CSCI 341 A3)",
    description="Admin API. Use **Try it out** on any endpoint. Errors from constraints and "
                "application checks are returned as `{\"error\": ...}` with HTTP 400/404/409.",
    version="1.0",
)


class AppError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError):
    return JSONResponse(status_code=exc.status, content={"error": exc.message})


@app.exception_handler(IntegrityError)
async def integrity_handler(_: Request, exc: IntegrityError):
    msg = str(exc.orig).split("\n")[0] if exc.orig else str(exc)
    diag = getattr(exc.orig, "diag", None)
    return JSONResponse(status_code=409, content={
        "error": "Database constraint violated - transaction rolled back.",
        "constraint": getattr(diag, "constraint_name", None),
        "table": getattr(diag, "table_name", None),
        "db_message": msg, "detail": getattr(diag, "message_detail", None)})


@app.exception_handler(DBAPIError)
async def dbapi_handler(_: Request, exc: DBAPIError):
    msg = str(exc.orig).split("\n")[0] if exc.orig else str(exc)
    return JSONResponse(status_code=400, content={"error": "Database error - transaction rolled back.",
                                                  "db_message": msg})


def rows(conn, sql, **p):
    return [dict(r._mapping) for r in conn.execute(text(sql), p)]


def one(conn, sql, **p):
    r = conn.execute(text(sql), p).first()
    return dict(r._mapping) if r else None


def must(conn, sql, what, **p):
    r = one(conn, sql, **p)
    if r is None:
        raise AppError(404, f"{what} not found")
    return r


# ====================================================================== models
class AuthorProfile(BaseModel):
    orcid: Optional[str] = None
    research_areas: List[str] = Field(default_factory=list)


class ReviewerProfile(BaseModel):
    years_experience: int = Field(ge=0)
    expertise: List[str] = Field(default_factory=list)


class UserIn(BaseModel):
    given_name: str
    surname: str
    email: str
    affiliation: str
    country: str
    phone_number: str
    author: Optional[AuthorProfile] = None
    reviewer: Optional[ReviewerProfile] = None

    model_config = {"json_schema_extra": {"example": {
        "given_name": "Test", "surname": "User", "email": "test.user@example.com",
        "affiliation": "NU", "country": "Kazakhstan", "phone_number": "+77000000000",
        "author": {"orcid": None, "research_areas": ["Databases"]},
        "reviewer": {"years_experience": 4, "expertise": ["Databases"]}}}}


class PaperAuthorIn(BaseModel):
    author_id: int
    author_position: int = Field(gt=0)
    is_corresponding: bool = False


class VersionIn(BaseModel):
    version_no: int = Field(gt=0)
    file_location: str
    uploaded_at: Optional[datetime] = None
    change_note: Optional[str] = None


class PaperIn(BaseModel):
    track_id: int
    title: str
    abstract: str
    submission_date: date
    status: str = "submitted"
    session_id: Optional[int] = None
    authors: List[PaperAuthorIn]
    keywords: List[str] = Field(default_factory=list)
    versions: List[VersionIn] = Field(default_factory=list)

    model_config = {"json_schema_extra": {"example": {
        "track_id": 1, "title": "A New Paper", "abstract": "About machine learning for databases.",
        "submission_date": "2026-02-01", "status": "submitted", "session_id": None,
        "authors": [{"author_id": 6, "author_position": 1, "is_corresponding": True}],
        "keywords": ["databases"],
        "versions": [{"version_no": 1, "file_location": "files/new/v1.pdf"}]}}}


class SessionAssignIn(BaseModel):
    session_id: Optional[int] = None


class StatusIn(BaseModel):
    status: str


class ReviewIn(BaseModel):
    paper_id: int
    reviewer_id: int
    overall_score: int
    recommendation: str
    comments_for_authors: str
    confidential_comments: Optional[str] = None
    review_submission_date: date

    model_config = {"json_schema_extra": {"example": {
        "paper_id": 8, "reviewer_id": 8, "overall_score": 4, "recommendation": "accept",
        "comments_for_authors": "Nice work.", "confidential_comments": None,
        "review_submission_date": "2026-04-01"}}}


class SessionIn(BaseModel):
    conference_id: int
    title: str
    session_date: date
    start_time: time
    end_time: time
    room_label: str
    chair_id: int

    model_config = {"json_schema_extra": {"example": {
        "conference_id": 1, "title": "New Session", "session_date": "2026-06-12",
        "start_time": "09:00:00", "end_time": "10:00:00", "room_label": "C303", "chair_id": 3}}}


# ====================================================================== checks
def check_no_self_review(conn, paper_id: int, reviewer_id: int):
    """Application check 1 (review side)."""
    if one(conn, "SELECT 1 FROM paper_author WHERE paper_id=:p AND author_id=:r",
           p=paper_id, r=reviewer_id):
        raise AppError(400, f"Self-review rejected: reviewer {reviewer_id} is an author of paper {paper_id}.")


def check_authors_not_reviewers(conn, paper_id: int, author_ids: List[int]):
    """Application check 1 (authorship side)."""
    if not author_ids:
        return
    bad = rows(conn, "SELECT reviewer_id FROM review WHERE paper_id=:p AND reviewer_id = ANY(:ids)",
               p=paper_id, ids=author_ids)
    if bad:
        ids = [b["reviewer_id"] for b in bad]
        raise AppError(400, f"Self-review rejected: user(s) {ids} already reviewed paper {paper_id} "
                            f"and cannot be added as authors.")


def check_session_assignment(conn, track_id: int, status: str, session_id: Optional[int]):
    """Application check 2."""
    if session_id is None:
        return
    if status != "accepted":
        raise AppError(400, f"Invalid session assignment: paper status is '{status}', only accepted "
                            f"papers can be scheduled.")
    s = must(conn, "SELECT conference_id FROM conference_session WHERE session_id=:s", "Session", s=session_id)
    t = must(conn, "SELECT conference_id FROM track WHERE track_id=:t", "Track", t=track_id)
    if s["conference_id"] != t["conference_id"]:
        raise AppError(400, f"Invalid session assignment: session {session_id} belongs to conference "
                            f"{s['conference_id']} but the paper's track belongs to conference "
                            f"{t['conference_id']}.")


def check_in_pool(conn, conference_id: int, reviewer_id: int, role: str):
    """Optional rule (enforced): chairs and reviewers must be in the conference reviewer pool."""
    if not one(conn, "SELECT 1 FROM conference_reviewer WHERE conference_id=:c AND reviewer_id=:r",
               c=conference_id, r=reviewer_id):
        raise AppError(400, f"{role} {reviewer_id} is not in the reviewer pool of conference {conference_id}.")


# ====================================================================== home
@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home():
    return """<html><head><title>CSCI 341 A3</title></head><body style="font-family:sans-serif">
<h2>Conference &amp; Paper Review Management System</h2>
<p>Admin interface: <a href="/docs">/docs (Swagger UI)</a></p>
<ul>
<li><a href="/users">/users</a></li><li><a href="/papers">/papers</a></li>
<li><a href="/reviews">/reviews</a></li><li><a href="/sessions">/sessions</a></li>
<li><a href="/conferences">/conferences</a></li><li><a href="/tracks">/tracks</a></li>
<li><a href="/reviewers">/reviewers</a></li><li><a href="/schedule">/schedule (view)</a></li>
</ul></body></html>"""


# ====================================================================== lookups (read-only)
@app.get("/conferences", tags=["read-only lookups"])
def list_conferences():
    with engine.connect() as c:
        confs = rows(c, "SELECT * FROM conference ORDER BY conference_id")
        for conf in confs:
            conf["hosts"] = [r["host_name"] for r in rows(
                c, "SELECT host_name FROM conference_host WHERE conference_id=:i ORDER BY 1", i=conf["conference_id"])]
            conf["reviewer_pool"] = [r["reviewer_id"] for r in rows(
                c, "SELECT reviewer_id FROM conference_reviewer WHERE conference_id=:i ORDER BY 1", i=conf["conference_id"])]
        return confs


@app.get("/tracks", tags=["read-only lookups"])
def list_tracks():
    with engine.connect() as c:
        return rows(c, "SELECT * FROM track ORDER BY track_id")


@app.get("/reviewers", tags=["read-only lookups"])
def list_reviewers():
    with engine.connect() as c:
        return rows(c, """SELECT r.reviewer_id, u.given_name || ' ' || u.surname AS full_name,
                          r.years_experience FROM reviewer r JOIN app_user u ON u.user_id=r.reviewer_id
                          ORDER BY 1""")


@app.get("/schedule", tags=["read-only lookups"])
def schedule():
    with engine.connect() as c:
        return rows(c, """SELECT * FROM accepted_paper_schedule
                          ORDER BY conference_id, session_date, start_time, session_id, paper_id""")


# ====================================================================== users
def load_user(c, uid):
    u = must(c, "SELECT * FROM app_user WHERE user_id=:i", "User", i=uid)
    a = one(c, "SELECT orcid FROM author WHERE author_id=:i", i=uid)
    if a:
        a["research_areas"] = [r["area_label"] for r in rows(
            c, "SELECT area_label FROM author_research_area WHERE author_id=:i ORDER BY 1", i=uid)]
    r = one(c, "SELECT years_experience FROM reviewer WHERE reviewer_id=:i", i=uid)
    if r:
        r["expertise"] = [x["area_label"] for x in rows(
            c, "SELECT area_label FROM reviewer_expertise WHERE reviewer_id=:i ORDER BY 1", i=uid)]
    u["author"], u["reviewer"] = a, r
    return u


def save_profiles(c, uid, body: UserIn):
    # Author profile
    if body.author is not None:
        c.execute(text("""INSERT INTO author(author_id, orcid) VALUES (:i, :o)
                          ON CONFLICT (author_id) DO UPDATE SET orcid = EXCLUDED.orcid"""),
                  {"i": uid, "o": body.author.orcid})
        c.execute(text("DELETE FROM author_research_area WHERE author_id=:i"), {"i": uid})
        for area in set(body.author.research_areas):
            c.execute(text("INSERT INTO author_research_area VALUES (:i, :a)"), {"i": uid, "a": area})
    else:
        c.execute(text("DELETE FROM author WHERE author_id=:i"), {"i": uid})  # RESTRICT if has papers
    # Reviewer profile
    if body.reviewer is not None:
        c.execute(text("""INSERT INTO reviewer(reviewer_id, years_experience) VALUES (:i, :y)
                          ON CONFLICT (reviewer_id) DO UPDATE SET years_experience = EXCLUDED.years_experience"""),
                  {"i": uid, "y": body.reviewer.years_experience})
        c.execute(text("DELETE FROM reviewer_expertise WHERE reviewer_id=:i"), {"i": uid})
        for area in set(body.reviewer.expertise):
            c.execute(text("INSERT INTO reviewer_expertise VALUES (:i, :a)"), {"i": uid, "a": area})
    else:
        c.execute(text("DELETE FROM reviewer WHERE reviewer_id=:i"), {"i": uid})  # RESTRICT if has reviews


def validate_user(body: UserIn):
    if body.author is None and body.reviewer is None:
        raise AppError(400, "A user must have an author role, a reviewer role, or both.")


USER_COLS = "given_name, surname, email, affiliation, country, phone_number"


@app.get("/users", tags=["users"])
def list_users():
    with engine.connect() as c:
        return [load_user(c, u["user_id"]) for u in rows(c, "SELECT user_id FROM app_user ORDER BY 1")]


@app.get("/users/{user_id}", tags=["users"])
def get_user(user_id: int):
    with engine.connect() as c:
        return load_user(c, user_id)


@app.post("/users", status_code=201, tags=["users"])
def create_user(body: UserIn):
    validate_user(body)
    with engine.begin() as c:
        uid = c.execute(text(f"""INSERT INTO app_user ({USER_COLS})
            VALUES (:given_name, :surname, :email, :affiliation, :country, :phone_number)
            RETURNING user_id"""), body.model_dump(include=set(USER_COLS.split(", ")))).scalar_one()
        save_profiles(c, uid, body)
        return load_user(c, uid)


@app.put("/users/{user_id}", tags=["users"])
def update_user(user_id: int, body: UserIn):
    validate_user(body)
    with engine.begin() as c:
        must(c, "SELECT 1 FROM app_user WHERE user_id=:i", "User", i=user_id)
        c.execute(text("""UPDATE app_user SET given_name=:given_name, surname=:surname, email=:email,
            affiliation=:affiliation, country=:country, phone_number=:phone_number WHERE user_id=:uid"""),
                  {**body.model_dump(include=set(USER_COLS.split(", "))), "uid": user_id})
        save_profiles(c, user_id, body)
        return load_user(c, user_id)


@app.delete("/users/{user_id}", tags=["users"])
def delete_user(user_id: int):
    with engine.begin() as c:
        must(c, "SELECT 1 FROM app_user WHERE user_id=:i", "User", i=user_id)
        c.execute(text("DELETE FROM app_user WHERE user_id=:i"), {"i": user_id})
    return {"deleted_user_id": user_id}


# ====================================================================== papers
def load_paper(c, pid):
    p = must(c, "SELECT * FROM paper WHERE paper_id=:i", "Paper", i=pid)
    p["authors"] = rows(c, """SELECT pa.author_id, u.given_name || ' ' || u.surname AS full_name,
                              pa.author_position, pa.is_corresponding
                              FROM paper_author pa JOIN app_user u ON u.user_id = pa.author_id
                              WHERE pa.paper_id=:i ORDER BY pa.author_position""", i=pid)
    p["keywords"] = [r["keyword"] for r in rows(c, "SELECT keyword FROM paper_keyword WHERE paper_id=:i ORDER BY 1", i=pid)]
    p["versions"] = rows(c, """SELECT version_no, file_location, uploaded_at, change_note FROM paper_version
                               WHERE paper_id=:i ORDER BY version_no DESC""", i=pid)
    p["current_version"] = p["versions"][0]["version_no"] if p["versions"] else None
    p["reviews"] = rows(c, "SELECT review_id, reviewer_id, overall_score, recommendation FROM review WHERE paper_id=:i ORDER BY 1", i=pid)
    return p


def validate_paper(body: PaperIn, creating: bool):
    if not body.authors:
        raise AppError(400, "A paper needs at least one author.")
    if sum(a.is_corresponding for a in body.authors) != 1:
        raise AppError(400, "A paper must have exactly one corresponding author.")
    if creating and not body.versions:
        raise AppError(400, "A new paper needs at least one version (file location).")


def save_paper_children(c, pid, body: PaperIn):
    c.execute(text("DELETE FROM paper_author WHERE paper_id=:p"), {"p": pid})
    for a in body.authors:
        c.execute(text("""INSERT INTO paper_author(paper_id, author_id, author_position, is_corresponding)
                          VALUES (:p, :a, :pos, :corr)"""),
                  {"p": pid, "a": a.author_id, "pos": a.author_position, "corr": a.is_corresponding})
    c.execute(text("DELETE FROM paper_keyword WHERE paper_id=:p"), {"p": pid})
    for k in set(body.keywords):
        c.execute(text("INSERT INTO paper_keyword VALUES (:p, :k)"), {"p": pid, "k": k})
    for v in body.versions:  # upsert supplied versions; existing ones not listed are kept
        c.execute(text("""INSERT INTO paper_version(paper_id, version_no, file_location, uploaded_at, change_note)
                          VALUES (:p, :n, :f, COALESCE(:u, CURRENT_TIMESTAMP), :note)
                          ON CONFLICT (paper_id, version_no) DO UPDATE
                          SET file_location=EXCLUDED.file_location, change_note=EXCLUDED.change_note"""),
                  {"p": pid, "n": v.version_no, "f": v.file_location, "u": v.uploaded_at, "note": v.change_note})


@app.get("/papers", tags=["papers"])
def list_papers(status: Optional[str] = None):
    with engine.connect() as c:
        ids = rows(c, "SELECT paper_id FROM paper WHERE (:s IS NULL OR status = :s) ORDER BY 1", s=status)
        return [load_paper(c, r["paper_id"]) for r in ids]


@app.get("/papers/{paper_id}", tags=["papers"])
def get_paper(paper_id: int):
    with engine.connect() as c:
        return load_paper(c, paper_id)


@app.post("/papers", status_code=201, tags=["papers"])
def create_paper(body: PaperIn):
    validate_paper(body, creating=True)
    with engine.begin() as c:
        check_session_assignment(c, body.track_id, body.status, body.session_id)
        pid = c.execute(text("""INSERT INTO paper(track_id, title, abstract, submission_date, status, session_id)
            VALUES (:track_id, :title, :abstract, :submission_date, :status, :session_id) RETURNING paper_id"""),
                        body.model_dump(include={"track_id", "title", "abstract", "submission_date",
                                                 "status", "session_id"})).scalar_one()
        save_paper_children(c, pid, body)
        return load_paper(c, pid)


@app.put("/papers/{paper_id}", tags=["papers"])
def update_paper(paper_id: int, body: PaperIn):
    validate_paper(body, creating=False)
    with engine.begin() as c:
        must(c, "SELECT 1 FROM paper WHERE paper_id=:i", "Paper", i=paper_id)
        check_authors_not_reviewers(c, paper_id, [a.author_id for a in body.authors])
        check_session_assignment(c, body.track_id, body.status, body.session_id)
        c.execute(text("""UPDATE paper SET track_id=:track_id, title=:title, abstract=:abstract,
            submission_date=:submission_date, status=:status, session_id=:session_id WHERE paper_id=:pid"""),
                  {**body.model_dump(include={"track_id", "title", "abstract", "submission_date",
                                              "status", "session_id"}), "pid": paper_id})
        save_paper_children(c, paper_id, body)
        return load_paper(c, paper_id)


@app.patch("/papers/{paper_id}/status", tags=["papers"])
def change_status(paper_id: int, body: StatusIn):
    """Change only the status. Rejected if the paper is scheduled and the new status is not 'accepted'."""
    with engine.begin() as c:
        p = must(c, "SELECT track_id, session_id FROM paper WHERE paper_id=:i", "Paper", i=paper_id)
        check_session_assignment(c, p["track_id"], body.status, p["session_id"])
        c.execute(text("UPDATE paper SET status=:s WHERE paper_id=:i"), {"s": body.status, "i": paper_id})
        return load_paper(c, paper_id)


@app.patch("/papers/{paper_id}/session", tags=["papers"])
def assign_session(paper_id: int, body: SessionAssignIn):
    """Assign a paper to a session (or unassign with null). Application check 2."""
    with engine.begin() as c:
        p = must(c, "SELECT track_id, status FROM paper WHERE paper_id=:i", "Paper", i=paper_id)
        check_session_assignment(c, p["track_id"], p["status"], body.session_id)
        c.execute(text("UPDATE paper SET session_id=:s WHERE paper_id=:i"), {"s": body.session_id, "i": paper_id})
        return load_paper(c, paper_id)


@app.post("/papers/{paper_id}/versions", status_code=201, tags=["papers"])
def add_version(paper_id: int, body: VersionIn):
    with engine.begin() as c:
        must(c, "SELECT 1 FROM paper WHERE paper_id=:i", "Paper", i=paper_id)
        c.execute(text("""INSERT INTO paper_version(paper_id, version_no, file_location, uploaded_at, change_note)
                          VALUES (:p, :n, :f, COALESCE(:u, CURRENT_TIMESTAMP), :note)"""),
                  {"p": paper_id, "n": body.version_no, "f": body.file_location,
                   "u": body.uploaded_at, "note": body.change_note})
        return load_paper(c, paper_id)


@app.delete("/papers/{paper_id}/versions/{version_no}", tags=["papers"])
def delete_version(paper_id: int, version_no: int):
    with engine.begin() as c:
        n = c.execute(text("SELECT COUNT(*) FROM paper_version WHERE paper_id=:p"), {"p": paper_id}).scalar_one()
        if n <= 1:
            raise AppError(400, "Cannot delete the only version of a paper.")
        r = c.execute(text("DELETE FROM paper_version WHERE paper_id=:p AND version_no=:v"),
                      {"p": paper_id, "v": version_no})
        if r.rowcount == 0:
            raise AppError(404, "Version not found")
        return load_paper(c, paper_id)


@app.delete("/papers/{paper_id}", tags=["papers"])
def delete_paper(paper_id: int):
    with engine.begin() as c:
        must(c, "SELECT 1 FROM paper WHERE paper_id=:i", "Paper", i=paper_id)
        c.execute(text("DELETE FROM paper WHERE paper_id=:i"), {"i": paper_id})
    return {"deleted_paper_id": paper_id, "note": "authorship, keywords, versions and reviews removed by cascade"}


# ====================================================================== reviews
def validate_review(c, body: ReviewIn):
    must(c, "SELECT 1 FROM paper WHERE paper_id=:i", "Paper", i=body.paper_id)
    must(c, "SELECT 1 FROM reviewer WHERE reviewer_id=:i", "Reviewer", i=body.reviewer_id)
    check_no_self_review(c, body.paper_id, body.reviewer_id)
    conf = one(c, """SELECT t.conference_id FROM paper p JOIN track t ON t.track_id=p.track_id
                     WHERE p.paper_id=:i""", i=body.paper_id)
    check_in_pool(c, conf["conference_id"], body.reviewer_id, "Reviewer")


REVIEW_COLS = ["paper_id", "reviewer_id", "overall_score", "recommendation", "comments_for_authors",
               "confidential_comments", "review_submission_date"]


@app.get("/reviews", tags=["reviews"])
def list_reviews():
    with engine.connect() as c:
        return rows(c, "SELECT * FROM review ORDER BY review_id")


@app.get("/reviews/{review_id}", tags=["reviews"])
def get_review(review_id: int):
    with engine.connect() as c:
        return must(c, "SELECT * FROM review WHERE review_id=:i", "Review", i=review_id)


@app.post("/reviews", status_code=201, tags=["reviews"])
def create_review(body: ReviewIn):
    with engine.begin() as c:
        validate_review(c, body)
        rid = c.execute(text(f"""INSERT INTO review ({', '.join(REVIEW_COLS)})
            VALUES ({', '.join(':' + k for k in REVIEW_COLS)}) RETURNING review_id"""),
                        body.model_dump()).scalar_one()
        return one(c, "SELECT * FROM review WHERE review_id=:i", i=rid)


@app.put("/reviews/{review_id}", tags=["reviews"])
def update_review(review_id: int, body: ReviewIn):
    with engine.begin() as c:
        must(c, "SELECT 1 FROM review WHERE review_id=:i", "Review", i=review_id)
        validate_review(c, body)
        c.execute(text(f"""UPDATE review SET {', '.join(f'{k}=:{k}' for k in REVIEW_COLS)}
                           WHERE review_id=:rid"""), {**body.model_dump(), "rid": review_id})
        return one(c, "SELECT * FROM review WHERE review_id=:i", i=review_id)


@app.delete("/reviews/{review_id}", tags=["reviews"])
def delete_review(review_id: int):
    with engine.begin() as c:
        must(c, "SELECT 1 FROM review WHERE review_id=:i", "Review", i=review_id)
        c.execute(text("DELETE FROM review WHERE review_id=:i"), {"i": review_id})
    return {"deleted_review_id": review_id}


# ====================================================================== sessions
SESSION_COLS = ["conference_id", "title", "session_date", "start_time", "end_time", "room_label", "chair_id"]


def load_session(c, sid):
    s = must(c, "SELECT * FROM conference_session WHERE session_id=:i", "Session", i=sid)
    s["papers"] = rows(c, "SELECT paper_id, title, status FROM paper WHERE session_id=:i ORDER BY 1", i=sid)
    return s


@app.get("/sessions", tags=["sessions"])
def list_sessions():
    with engine.connect() as c:
        return [load_session(c, r["session_id"]) for r in rows(c, "SELECT session_id FROM conference_session ORDER BY 1")]


@app.get("/sessions/{session_id}", tags=["sessions"])
def get_session(session_id: int):
    with engine.connect() as c:
        return load_session(c, session_id)


@app.post("/sessions", status_code=201, tags=["sessions"])
def create_session(body: SessionIn):
    with engine.begin() as c:
        must(c, "SELECT 1 FROM conference WHERE conference_id=:i", "Conference", i=body.conference_id)
        check_in_pool(c, body.conference_id, body.chair_id, "Session chair")
        sid = c.execute(text(f"""INSERT INTO conference_session ({', '.join(SESSION_COLS)})
            VALUES ({', '.join(':' + k for k in SESSION_COLS)}) RETURNING session_id"""),
                        body.model_dump()).scalar_one()
        return load_session(c, sid)


@app.put("/sessions/{session_id}", tags=["sessions"])
def update_session(session_id: int, body: SessionIn):
    with engine.begin() as c:
        must(c, "SELECT 1 FROM conference_session WHERE session_id=:i", "Session", i=session_id)
        check_in_pool(c, body.conference_id, body.chair_id, "Session chair")
        # Application check 2: changing the session's conference must not break assigned papers.
        bad = rows(c, """SELECT p.paper_id FROM paper p JOIN track t ON t.track_id=p.track_id
                         WHERE p.session_id=:s AND t.conference_id <> :c""",
                   s=session_id, c=body.conference_id)
        if bad:
            raise AppError(400, f"Invalid session assignment: papers {[b['paper_id'] for b in bad]} in this "
                                f"session belong to another conference. Unassign them first.")
        c.execute(text(f"""UPDATE conference_session SET {', '.join(f'{k}=:{k}' for k in SESSION_COLS)}
                           WHERE session_id=:sid"""), {**body.model_dump(), "sid": session_id})
        return load_session(c, session_id)


@app.delete("/sessions/{session_id}", tags=["sessions"])
def delete_session(session_id: int):
    with engine.begin() as c:
        must(c, "SELECT 1 FROM conference_session WHERE session_id=:i", "Session", i=session_id)
        c.execute(text("DELETE FROM conference_session WHERE session_id=:i"), {"i": session_id})
    return {"deleted_session_id": session_id, "note": "papers in this session were unassigned (ON DELETE SET NULL)"}
