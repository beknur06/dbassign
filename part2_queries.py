"""CSCI 341 Assignment 3 - Part 2: SQL operations through Python + SQLAlchemy.

Every task prints its number, the SQL statement, the bound parameters and the result.
Mutations (3.x, 4.x) run inside a transaction that is ROLLED BACK at the end, so each
task runs against the original seed dataset.

Usage:  python part2_queries.py            (prints to console)
        python part2_queries.py > part2_output.txt
"""
import sys

from sqlalchemy import text

from db import get_engine, run_sql_file

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

TABLES = ["app_user", "author", "author_research_area", "reviewer", "reviewer_expertise",
          "conference", "conference_host", "conference_reviewer", "track", "conference_session",
          "paper", "paper_keyword", "paper_author", "paper_version", "review"]

# Query parameter values (documented in README)
PARAMS = {
    "arman_email": "arman.armanov@example.com",
    "arman_new_phone": "+77773414141",
    "amina_email": "amina.aminova@example.com",
    "astana": "Astana",
    "ml_pattern": "%machine learning%",
    "paper_id_53": 1,
    "conference_id_54": 1,
    "expertise_54": "Databases",
    "min_years_54": 3,
}


# ----------------------------------------------------------------- helpers
def header(title):
    print("\n" + "=" * 90)
    print(title)
    print("=" * 90)


def print_table(result):
    cols = list(result.keys())
    rows = [["NULL" if v is None else str(v) for v in r] for r in result.fetchall()]
    widths = [max([len(c)] + [len(r[i]) for r in rows]) for i, c in enumerate(cols)]
    line = "+".join("-" * (w + 2) for w in widths)
    print(" | ".join(c.ljust(w) for c, w in zip(cols, widths)))
    print(line)
    for r in rows:
        print(" | ".join(v.ljust(w) for v, w in zip(r, widths)))
    print(f"({len(rows)} row{'s' if len(rows) != 1 else ''})")


def run(conn, sql, params=None, show=True, label=None):
    """Execute SQL with bound parameters, echo the statement and print rows / rowcount."""
    if label:
        print(f"\n-- {label}")
    print("SQL:" + "\n    " + "\n    ".join(sql.strip().splitlines()))
    if params:
        print(f"PARAMS: {params}")
    res = conn.execute(text(sql), params or {})
    if res.returns_rows:
        if show:
            print_table(res)
    elif res.rowcount >= 0:
        print(f"-> rows affected: {res.rowcount}")
    else:
        print("-> OK")
    return res


# ------------------------------------------------------------------- tasks
def task1_create(engine):
    header("TASK 1  Create statements (executing sql/schema.sql)")
    with engine.begin() as conn:
        run_sql_file(conn, "schema.sql")
        res = conn.execute(text(
            "SELECT table_name, table_type FROM information_schema.tables "
            "WHERE table_schema = 'public' ORDER BY table_type, table_name"))
        print_table(res)
        res = conn.execute(text(
            "SELECT tc.table_name, tc.constraint_type, COUNT(*) AS n "
            "FROM information_schema.table_constraints tc "
            "WHERE tc.table_schema='public' AND tc.constraint_type IN "
            "('PRIMARY KEY','FOREIGN KEY','UNIQUE','CHECK') "
            "GROUP BY tc.table_name, tc.constraint_type ORDER BY 1, 2"))
        print("\nConstraints per table (CHECK includes NOT NULL checks):")
        print_table(res)


def task2_insert(engine):
    header("TASK 2  Insert statements (executing sql/seed.sql) + row counts")
    with engine.begin() as conn:
        run_sql_file(conn, "seed.sql")
        union = " UNION ALL ".join(f"SELECT '{t}' AS table_name, COUNT(*) AS row_count FROM {t}"
                                   for t in TABLES)
        print_table(conn.execute(text(union)))


def task3_updates(engine):
    header("TASK 3.1  Update phone number of Arman Armanov (by email)")
    with engine.connect() as conn:
        trans = conn.begin()
        sel = "SELECT user_id, given_name, surname, email, phone_number FROM app_user WHERE email = :email"
        p = {"email": PARAMS["arman_email"]}
        run(conn, sel, p, label="BEFORE")
        run(conn, "UPDATE app_user SET phone_number = :phone WHERE email = :email",
            {"phone": PARAMS["arman_new_phone"], **p}, label="UPDATE")
        run(conn, sel, p, label="AFTER")
        trans.rollback()
        print("-- ROLLBACK (seed data restored)")

    header("TASK 3.2  Conditional UPDATE of review deadlines (+7 days Astana, +3 days otherwise)")
    with engine.connect() as conn:
        trans = conn.begin()
        sel = "SELECT conference_id, acronym, city, review_deadline FROM conference ORDER BY conference_id"
        run(conn, sel, label="BEFORE")
        run(conn, """
UPDATE conference
SET review_deadline = review_deadline + CASE WHEN city = :city THEN 7 ELSE 3 END""",
            {"city": PARAMS["astana"]}, label="UPDATE (date + integer days)")
        run(conn, sel, label="AFTER")
        trans.rollback()
        print("-- ROLLBACK (seed data restored)")


def task4_deletes(engine):
    header("TASK 4.1  Delete withdrawn papers whose corresponding author is Amina Aminova")
    with engine.connect() as conn:
        trans = conn.begin()
        p = {"email": PARAMS["amina_email"]}
        before = """
SELECT p.paper_id, p.title, p.status,
       (SELECT COUNT(*) FROM paper_author  x WHERE x.paper_id = p.paper_id) AS authors,
       (SELECT COUNT(*) FROM paper_keyword x WHERE x.paper_id = p.paper_id) AS keywords,
       (SELECT COUNT(*) FROM paper_version x WHERE x.paper_id = p.paper_id) AS versions,
       (SELECT COUNT(*) FROM review        x WHERE x.paper_id = p.paper_id) AS reviews
FROM paper p ORDER BY p.paper_id"""
        run(conn, before, label="BEFORE: all papers with dependent row counts")
        counts = "SELECT " + ", ".join(f"(SELECT COUNT(*) FROM {t}) AS {t}" for t in
                                       ["app_user", "conference", "track", "paper", "paper_author",
                                        "paper_keyword", "paper_version", "review"])
        run(conn, counts, label="BEFORE: table counts")
        run(conn, """
DELETE FROM paper p
WHERE p.status = 'withdrawn'
  AND EXISTS (SELECT 1
              FROM paper_author pa
              JOIN app_user u ON u.user_id = pa.author_id
              WHERE pa.paper_id = p.paper_id
                AND pa.is_corresponding
                AND u.email = :email)
RETURNING p.paper_id, p.title""", p,
            label="DELETE (paper_author, paper_keyword, paper_version, review removed by ON DELETE CASCADE)")
        run(conn, before, label="AFTER: all papers")
        run(conn, counts, label="AFTER: table counts (users, conferences, tracks unchanged)")
        trans.rollback()
        print("-- ROLLBACK (seed data restored)")

    header("TASK 4.2  Delete empty sessions of conferences held in Astana")
    with engine.connect() as conn:
        trans = conn.begin()
        sel = """
SELECT s.session_id, s.title, c.acronym, c.city,
       (SELECT COUNT(*) FROM paper p WHERE p.session_id = s.session_id) AS papers
FROM conference_session s JOIN conference c ON c.conference_id = s.conference_id
ORDER BY s.session_id"""
        run(conn, sel, label="BEFORE")
        run(conn, """
DELETE FROM conference_session s
USING conference c
WHERE c.conference_id = s.conference_id
  AND c.city = :city
  AND NOT EXISTS (SELECT 1 FROM paper p WHERE p.session_id = s.session_id)
RETURNING s.session_id, s.title""", {"city": PARAMS["astana"]}, label="DELETE")
        run(conn, sel, label="AFTER")
        run(conn, "SELECT conference_id, acronym, city FROM conference ORDER BY conference_id",
            label="AFTER: conferences kept")
        trans.rollback()
        print("-- ROLLBACK (seed data restored)")


def task5_simple(engine):
    with engine.connect() as conn:
        header("TASK 5.1  Accepted papers with corresponding author, track and conference")
        run(conn, """
SELECT p.paper_id, p.title,
       u.given_name || ' ' || u.surname AS corresponding_author, u.email,
       t.name AS track_name, c.conference_id, c.acronym
FROM paper p
JOIN track t      ON t.track_id = p.track_id
JOIN conference c ON c.conference_id = t.conference_id
LEFT JOIN paper_author pa ON pa.paper_id = p.paper_id AND pa.is_corresponding
LEFT JOIN app_user u      ON u.user_id = pa.author_id
WHERE p.status = :status
ORDER BY p.paper_id""", {"status": "accepted"})

        header("TASK 5.2  Papers whose abstract contains 'machine learning' (case-insensitive)")
        run(conn, """
SELECT paper_id, title, abstract
FROM paper
WHERE abstract ILIKE :pattern
ORDER BY paper_id""", {"pattern": PARAMS["ml_pattern"]})

        header("TASK 5.3  All versions of a selected paper, newest first")
        run(conn, """
SELECT version_no, file_location, uploaded_at
FROM paper_version
WHERE paper_id = :paper_id
ORDER BY version_no DESC""", {"paper_id": PARAMS["paper_id_53"]})

        header("TASK 5.4  Reviewers in a conference pool with expertise 'Databases' and >= 3 years")
        run(conn, """
SELECT u.user_id AS reviewer_id, u.given_name || ' ' || u.surname AS full_name, u.email
FROM conference_reviewer cr
JOIN reviewer r ON r.reviewer_id = cr.reviewer_id
JOIN app_user u ON u.user_id = r.reviewer_id
WHERE cr.conference_id = :conference_id
  AND r.years_experience >= :min_years
  AND EXISTS (SELECT 1 FROM reviewer_expertise e
              WHERE e.reviewer_id = r.reviewer_id AND e.area_label = :area)
ORDER BY u.user_id""", {"conference_id": PARAMS["conference_id_54"],
                         "min_years": PARAMS["min_years_54"], "area": PARAMS["expertise_54"]})


def task6_complex(engine):
    with engine.connect() as conn:
        header("TASK 6.1  Per track: distinct papers and distinct authors (zero for empty tracks)")
        run(conn, """
SELECT t.track_id, t.name, t.conference_id,
       COUNT(DISTINCT p.paper_id)   AS paper_count,
       COUNT(DISTINCT pa.author_id) AS author_count
FROM track t
LEFT JOIN paper p         ON p.track_id = t.track_id
LEFT JOIN paper_author pa ON pa.paper_id = p.paper_id
GROUP BY t.track_id, t.name, t.conference_id
ORDER BY t.track_id""")

        header("TASK 6.2  Per reviewer: number of completed reviews and average overall score")
        run(conn, """
SELECT r.reviewer_id, u.given_name || ' ' || u.surname AS full_name,
       COUNT(rv.review_id)             AS review_count,
       ROUND(AVG(rv.overall_score), 2) AS avg_overall_score
FROM reviewer r
JOIN app_user u     ON u.user_id = r.reviewer_id
LEFT JOIN review rv ON rv.reviewer_id = r.reviewer_id
GROUP BY r.reviewer_id, u.given_name, u.surname
ORDER BY r.reviewer_id""")

        header("TASK 6.3  Per conference: total papers, accepted papers, average review score")
        run(conn, """
WITH paper_counts AS (
    SELECT t.conference_id,
           COUNT(*)                                    AS total_papers,
           COUNT(*) FILTER (WHERE p.status = 'accepted') AS accepted_papers
    FROM paper p JOIN track t ON t.track_id = p.track_id
    GROUP BY t.conference_id
), review_scores AS (
    SELECT t.conference_id, AVG(rv.overall_score) AS avg_score
    FROM review rv
    JOIN paper p ON p.paper_id = rv.paper_id
    JOIN track t ON t.track_id = p.track_id
    GROUP BY t.conference_id
)
SELECT c.conference_id, c.acronym,
       COALESCE(pc.total_papers, 0)    AS total_papers,
       COALESCE(pc.accepted_papers, 0) AS accepted_papers,
       ROUND(rs.avg_score, 2)          AS avg_overall_score
FROM conference c
LEFT JOIN paper_counts  pc ON pc.conference_id = c.conference_id
LEFT JOIN review_scores rs ON rs.conference_id = c.conference_id
ORDER BY c.conference_id""")

        header("TASK 6.4  Reviewers with more reviews than the average per reviewer (incl. zero)")
        run(conn, """
WITH review_counts AS (
    SELECT r.reviewer_id, COUNT(rv.review_id) AS review_count
    FROM reviewer r
    LEFT JOIN review rv ON rv.reviewer_id = r.reviewer_id
    GROUP BY r.reviewer_id
), overall AS (
    SELECT AVG(review_count) AS avg_reviews FROM review_counts
)
SELECT rc.reviewer_id, u.given_name || ' ' || u.surname AS full_name,
       rc.review_count, ROUND(o.avg_reviews, 3) AS overall_average
FROM review_counts rc
JOIN app_user u ON u.user_id = rc.reviewer_id
CROSS JOIN overall o
WHERE rc.review_count > o.avg_reviews
ORDER BY rc.review_count DESC, rc.reviewer_id""")


def task7_derived(engine):
    with engine.connect() as conn:
        header("TASK 7  Acceptance rate per conference (derived attribute)")
        run(conn, """
SELECT conference_id, acronym, accepted_count, rejected_count,
       ROUND(100.0 * accepted_count / NULLIF(accepted_count + rejected_count, 0), 2)
           AS acceptance_rate
FROM (
    SELECT c.conference_id, c.acronym,
           COUNT(p.paper_id) FILTER (WHERE p.status = 'accepted') AS accepted_count,
           COUNT(p.paper_id) FILTER (WHERE p.status = 'rejected') AS rejected_count
    FROM conference c
    LEFT JOIN track t ON t.conference_id = c.conference_id
    LEFT JOIN paper p ON p.track_id = t.track_id
    GROUP BY c.conference_id, c.acronym
) x
ORDER BY conference_id""")


VIEW_SQL = """
CREATE OR REPLACE VIEW accepted_paper_schedule AS
SELECT p.paper_id,
       p.title                            AS paper_title,
       c.conference_id,
       c.acronym                          AS conference_acronym,
       t.name                             AS track_name,
       s.session_id,
       s.title                            AS session_title,
       s.session_date,
       s.start_time,
       s.end_time,
       s.room_label,
       ch.given_name || ' ' || ch.surname AS chair_full_name,
       ca.given_name || ' ' || ca.surname AS corresponding_author_name,
       ca.email                           AS corresponding_author_email
FROM paper p
JOIN conference_session s ON s.session_id = p.session_id
JOIN track t              ON t.track_id = p.track_id
JOIN conference c         ON c.conference_id = s.conference_id
JOIN app_user ch          ON ch.user_id = s.chair_id
LEFT JOIN paper_author pa ON pa.paper_id = p.paper_id AND pa.is_corresponding
LEFT JOIN app_user ca     ON ca.user_id = pa.author_id"""


def task8_view(engine):
    header("TASK 8  View accepted_paper_schedule")
    with engine.begin() as conn:
        run(conn, VIEW_SQL, label="CREATE VIEW")
    with engine.connect() as conn:
        run(conn, """
SELECT *
FROM accepted_paper_schedule
ORDER BY conference_id, session_date, start_time, session_id, paper_id""", label="QUERY VIEW")


def main():
    engine = get_engine()
    task1_create(engine)
    task2_insert(engine)
    task3_updates(engine)
    task4_deletes(engine)
    task5_simple(engine)
    task6_complex(engine)
    task7_derived(engine)
    task8_view(engine)
    print("\nAll tasks finished. Database is in its original seed state.")


if __name__ == "__main__":
    main()
