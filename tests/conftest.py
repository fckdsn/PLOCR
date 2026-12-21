import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "worker"))
sys.path.insert(0, str(ROOT / "tests" / "support"))


def pytest_addoption(parser):
    parser.addoption(
        "--mysql",
        action="store_true",
        help=(
            "Run MySQL integration tests in a disposable database. On Windows, "
            "start a private MariaDB from PLOCR_TEST_MARIADB_BIN or C:/xampp/mysql/bin. "
            "Alternatively set PLOCR_TEST_MYSQL_HOST, PORT, USER and PASSWORD."
        ),
    )
