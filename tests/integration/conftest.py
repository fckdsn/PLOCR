"""Real database fixtures: production schema in a uniquely named test database."""
import os
from pathlib import Path
import re
from uuid import uuid4

import pymysql
import pytest

from mariadb_server import private_mariadb


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def mysql_server(request, tmp_path_factory):
    if not request.config.getoption("--mysql"):
        pytest.skip("Real database tests: run pytest --mysql (private MariaDB on Windows).")
    if os.environ.get("PLOCR_TEST_MYSQL_HOST"):
        yield {
            "host": os.environ["PLOCR_TEST_MYSQL_HOST"],
            "port": int(os.environ.get("PLOCR_TEST_MYSQL_PORT", "3306")),
            "user": os.environ.get("PLOCR_TEST_MYSQL_USER", "root"),
            "password": os.environ.get("PLOCR_TEST_MYSQL_PASSWORD", ""),
        }
    else:
        with private_mariadb(tmp_path_factory.mktemp("mariadb")) as settings:
            yield settings


@pytest.fixture(scope="session")
def mysql_database(mysql_server):
    # Never select, clear or drop the application's database.
    database = "plocr_test_" + uuid4().hex
    settings = dict(
        mysql_server,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
        connect_timeout=5,
        read_timeout=10,
        write_timeout=10,
    )
    with pymysql.connect(**settings) as administrator:
        with administrator.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        try:
            with pymysql.connect(**settings, database=database) as connection:
                schema = (ROOT / "sql" / "schema.sql").read_text(encoding="utf-8-sig")
                schema = re.sub(r"--[^\n]*", "", schema)
                with connection.cursor() as cursor:
                    for statement in schema.split(";"):
                        statement = statement.strip()
                        if statement and not re.match(r"(?:CREATE DATABASE|USE)\b", statement, re.IGNORECASE):
                            cursor.execute(statement)
            yield dict(settings, database=database)
        finally:
            if not re.fullmatch(r"plocr_test_[0-9a-f]{32}", database):
                raise RuntimeError("Refusing cleanup outside the generated test database.")
            with administrator.cursor() as cursor:
                cursor.execute(f"DROP DATABASE `{database}`")


@pytest.fixture
def mysql_connection(mysql_database):
    with pymysql.connect(**mysql_database) as connection:
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM scan_jobs")
            cursor.execute("DELETE FROM procedures")
        try:
            yield connection
        finally:
            connection.rollback()
