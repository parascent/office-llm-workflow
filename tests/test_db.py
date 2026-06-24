# tests/test_db.py
import pytest
from db import run_tests, TestReport


SCHEMA = """
CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT NOT NULL);
"""


def test_should_error_passes_when_constraint_violated():
    tests = [{
        "name": "reject_null_email",
        "type": "should_error",
        "sql": "INSERT INTO users (id, email) VALUES (1, NULL);",
        "expected_error_substring": "NOT NULL",
    }]
    report = run_tests(SCHEMA, tests)
    assert report.passed == 1 and report.failed == 0
    assert report.results[0].ok is True


def test_should_error_fails_when_no_error():
    tests = [{
        "name": "reject_null_email",
        "type": "should_error",
        "sql": "INSERT INTO users (id, email) VALUES (1, 'a@b.c');",
        "expected_error_substring": "NOT NULL",
    }]
    report = run_tests(SCHEMA, tests)
    assert report.failed == 1
    assert "expected an error" in report.results[0].detail.lower()


def test_should_equal_passes():
    tests = [{
        "name": "empty_count",
        "type": "should_equal",
        "query": "SELECT count(*) FROM users;",
        "expected_value": 0,
    }]
    report = run_tests(SCHEMA, tests)
    assert report.passed == 1


def test_should_equal_fails_on_wrong_value():
    tests = [{
        "name": "wrong",
        "type": "should_equal",
        "query": "SELECT count(*) FROM users;",
        "expected_value": 5,
    }]
    report = run_tests(SCHEMA, tests)
    assert report.failed == 1


def test_tests_are_isolated():
    # test A inserts a row; test B counts zero. Both must pass if isolated.
    tests = [
        {"name": "insert_one", "type": "should_equal",
         "setup": "INSERT INTO users (id, email) VALUES (1,'a@b.c');",
         "query": "SELECT count(*) FROM users;", "expected_value": 1},
        {"name": "count_zero", "type": "should_equal",
         "query": "SELECT count(*) FROM users;", "expected_value": 0},
    ]
    report = run_tests(SCHEMA, tests)
    assert report.failed == 0, report.results
