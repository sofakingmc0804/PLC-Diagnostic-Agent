"""Tests for PLCDiagnostic.read_diagnostic_tags().

Covers the three outcomes a single tag read can have: a clean success,
a pylogix-reported error status, and a raised exception (e.g. a dropped
connection mid-read).
"""

from helpers import fake_response


def test_reads_mixed_success_and_failure_and_exception(diag):
    def read_side_effect(tag_name):
        if tag_name == "GoodTag":
            return fake_response("Success", 42)
        if tag_name == "BadTag":
            return fake_response("Path segment error", None)
        raise ConnectionError("lost connection")

    diag.comm.Read.side_effect = read_side_effect

    results = diag.read_diagnostic_tags(["GoodTag", "BadTag", "ExplodingTag"])

    assert results["GoodTag"] == {"value": 42, "status": "OK"}
    assert results["BadTag"] == {"value": None, "status": "Path segment error"}
    assert results["ExplodingTag"]["value"] is None
    assert results["ExplodingTag"]["status"] == "exception: lost connection"

    # The same dict is stashed on findings for the report.
    assert diag.findings["tags"]["live_values"] == results


def test_reads_empty_tag_list_returns_empty_results(diag):
    results = diag.read_diagnostic_tags([])

    assert results == {}
    diag.comm.Read.assert_not_called()
