"""(Re)create the schema and load the seed data. Restores the initial dataset.

Usage:  python init_db.py
"""
from sqlalchemy import text

from db import get_engine, run_sql_file

TABLES = ["app_user", "author", "author_research_area", "reviewer", "reviewer_expertise",
          "conference", "conference_host", "conference_reviewer", "track", "conference_session",
          "paper", "paper_keyword", "paper_author", "paper_version", "review"]


def main():
    engine = get_engine()
    with engine.begin() as conn:
        run_sql_file(conn, "schema.sql")
        run_sql_file(conn, "seed.sql")
        for t in TABLES:
            n = conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one()
            print(f"{t:22s} {n}")
    print("Database created and seeded.")


if __name__ == "__main__":
    main()
