"""Private Windows MariaDB process for tests, without a Windows service.

All database files and logs live in pytest's temporary directory. This helper
does not read the application's database configuration or XAMPP's my.ini.
"""
import os
from contextlib import contextmanager
from pathlib import Path
import socket
import subprocess
import time

import pymysql


def _connect(settings):
    return pymysql.connect(**settings, connect_timeout=1, read_timeout=2)


def _stop_server(process, settings):
    if process.poll() is not None:
        return
    try:
        with _connect(settings) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SHUTDOWN")
    except pymysql.MySQLError:
        pass
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.terminate()
        process.wait(timeout=10)


@contextmanager
def private_mariadb(directory):
    if os.name != "nt":
        raise RuntimeError(
            "Set PLOCR_TEST_MYSQL_HOST/PORT/USER/PASSWORD for a test server. "
            "Automatic private MariaDB startup is supported on Windows."
        )
    binary_dir = Path(os.environ.get("PLOCR_TEST_MARIADB_BIN", r"C:\xampp\mysql\bin"))
    initializer = binary_dir / "mysql_install_db.exe"
    server = binary_dir / "mysqld.exe"
    if not initializer.is_file() or not server.is_file():
        raise RuntimeError(
            "Set PLOCR_TEST_MARIADB_BIN to the MariaDB bin directory, "
            "or PLOCR_TEST_MYSQL_HOST/PORT/USER/PASSWORD to an existing test server."
        )

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    settings = {"host": "127.0.0.1", "port": port, "user": "root", "password": ""}
    data_dir = directory / "data"
    bootstrap = subprocess.run(
        [str(initializer), f"--datadir={data_dir}", f"--port={port}"],
        cwd=directory,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=60,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if bootstrap.returncode:
        raise RuntimeError(f"MariaDB initialization failed: {bootstrap.stdout}\n{bootstrap.stderr}")

    error_log = directory / "mariadb-error.log"
    with (directory / "mariadb-console.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [
                str(server), "--no-defaults",
                f"--basedir={binary_dir.parent}", f"--datadir={data_dir}",
                f"--port={port}", "--bind-address=127.0.0.1", "--skip-name-resolve",
                "--innodb-buffer-pool-size=32M", f"--log-error={error_log}",
                f"--pid-file={directory / 'mariadb.pid'}",
            ],
            cwd=directory,
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        try:
            deadline = time.monotonic() + 20
            last_error = None
            while time.monotonic() < deadline and process.poll() is None:
                try:
                    with _connect(settings):
                        break
                except pymysql.MySQLError as error:
                    last_error = error
                    if error.args and error.args[0] in (1045, 1130, 1524):
                        raise RuntimeError(f"Private MariaDB authentication failed: {error}") from error
                    time.sleep(0.1)
            else:
                details = error_log.read_text(encoding="utf-8", errors="replace") if error_log.exists() else ""
                raise RuntimeError(f"Cannot connect to private MariaDB: {last_error}. {details}")
            yield settings
        finally:
            _stop_server(process, settings)
