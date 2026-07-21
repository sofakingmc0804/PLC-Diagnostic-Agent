"""Tests for report formatting: save_report() and print_report().

These are the "does the collected data actually reach the human/JSON
output" checks, kept separate from the diagnosis logic itself.
"""

import json


def test_save_report_writes_valid_json(diag, tmp_path):
    diag.findings["diagnosis"] = {"case": "CASE_C_SCALING", "detail": "scaling wrong"}
    out_file = tmp_path / "diagnostic_report.json"

    diag.save_report(str(out_file))

    assert out_file.exists()
    on_disk = json.loads(out_file.read_text())
    assert on_disk["diagnosis"]["case"] == "CASE_C_SCALING"
    assert on_disk["controller_ip"] == "10.0.0.1"


def test_print_report_includes_key_sections(diag, capsys):
    diag.findings["controller"] = {"product": "1769-L18ER-BB1B", "status": "connected",
                                    "revision": "33.11"}
    diag.findings["modules"] = {1: {"name": "1734-OE2C", "vendor": "Rockwell Automation",
                                     "type": "Analog Output", "revision": "3.1"}}
    diag.findings["oe2c_analysis"] = {"slot": 1}
    diag.findings["diagnosis"] = {"case": "CASE_C_SCALING", "detail": "scaling wrong"}
    diag.findings["tags"] = {"live_values": {"HMI_Speed_SP": {"value": 30, "status": "OK"}}}

    diag.print_report()

    out = capsys.readouterr().out
    assert "PLC DIAGNOSTIC REPORT" in out
    assert "1769-L18ER-BB1B" in out
    assert "1734-OE2C" in out
    assert "CASE_C_SCALING" in out
    assert "HMI_Speed_SP = 30 (OK)" in out
