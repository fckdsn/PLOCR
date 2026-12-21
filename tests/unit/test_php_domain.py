"""Run the PHP unit suite; launching PHP does not make these integration tests."""
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PHP_TEST = ROOT / "tests" / "php" / "unit_test.php"


def _php_binary():
    found = shutil.which("php")
    if found:
        return found
    xampp = Path(r"C:\xampp\php\php.exe")
    if xampp.is_file():
        return str(xampp)
    return None


def test_php_domain_suite_has_at_least_ten_passing_cases():
    # Arrange
    php = _php_binary()
    assert php is not None, "PHP is required to run tests/php/unit_test.php"

    # Act
    result = subprocess.run(
        [php, str(PHP_TEST)],
        capture_output=True,
        text=True,
        check=False,
    )

    # Assert
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.count("PASS ") >= 10
