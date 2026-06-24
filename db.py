# db.py
"""SQLite test substrate.

SQLite is the *execution engine* for verifying schema + approved tests, NOT the
persistence store. Production may run Postgres; tests run against SQLite's
dialect for speed, with translate targeting the real dialect separately.
"""
import sqlite3
from dataclasses import dataclass, field


@dataclass
class TestResult:
    name: str
    ok: bool
    detail: str = ""


@dataclass
class TestReport:
    # Not a pytest test class — tell the collector to leave it alone.
    __test__ = False
    results: list = field(default_factory=list)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.ok)

    @property
    def failed(self) -> int:
        return sum(1 for r in self.results if not r.ok)

    @property
    def all_passed(self) -> bool:
        return self.failed == 0 and len(self.results) > 0


def run_tests(schema_sql: str, tests: list, dialect: str = "sqlite") -> TestReport:
    """Load schema into a fresh in-memory DB, then run each test in isolation.

    Every test runs inside a SAVEPOINT that is rolled back, so tests don't
    pollute each other regardless of order.
    """
    report = TestReport()
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(schema_sql)
        for t in tests:
            report.results.append(_run_one(conn, t))
    finally:
        conn.close()
    return report


def _exec_setup(conn: sqlite3.Connection, script: str):
    """Run optional multi-statement setup WITHOUT committing.

    We can't use ``conn.executescript`` here — it issues an implicit COMMIT
    that would destroy the surrounding SAVEPOINT and break test isolation.
    Splitting on ';' and executing each statement individually keeps us inside
    the savepoint so ``ROLLBACK TO s`` can undo the setup.
    """
    if not script or not script.strip():
        return
    for stmt in script.split(";"):
        stmt = stmt.strip()
        if stmt:
            conn.execute(stmt)


def _run_one(conn: sqlite3.Connection, t: dict) -> TestResult:
    name = t["name"]
    ttype = t["type"]
    try:
        conn.execute("SAVEPOINT s")
        try:
            if ttype == "should_error":
                try:
                    _exec_setup(conn, t.get("setup", ""))
                    conn.execute(t["sql"])
                    return TestResult(name, False,
                                      "expected an error but statement succeeded")
                except sqlite3.Error as e:
                    want = t.get("expected_error_substring", "")
                    if want.lower() in str(e).lower():
                        return TestResult(name, True, str(e))
                    return TestResult(name, False,
                                      f"error raised but missing substring {want!r}: {e}")
            elif ttype == "should_equal":
                _exec_setup(conn, t.get("setup", ""))
                cur = conn.execute(t["query"])
                got = cur.fetchone()[0]
                if got == t["expected_value"]:
                    return TestResult(name, True)
                return TestResult(name, False,
                                  f"expected {t['expected_value']!r}, got {got!r}")
            else:
                return TestResult(name, False, f"unknown test type {ttype!r}")
        finally:
            conn.execute("ROLLBACK TO s")
            conn.execute("RELEASE s")
    except sqlite3.Error as e:
        return TestResult(name, False, f"unexpected error: {e}")
