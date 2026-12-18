"""Tests for CLI entrypoints, missing-pylogix handling, and edge cases."""

import json
import sys
from unittest.mock import MagicMock

import pytest

from helpers import fake_device, fake_module, fake_response, fake_tag
import plc_diagnostic as pd


def test_connect_returns_false_when_pylogix_missing(monkeypatch, capsys):
    monkeypatch.setattr(pd, "PLC", None)
    diag = pd.PLCDiagnostic("10.0.0.5")

    ok = diag.connect()

    assert ok is False
    assert diag.findings["controller"]["status"] == "failed: pylogix not installed"
    out = capsys.readouterr().out
    assert "pylogix not installed" in out


def test_save_report_creates_missing_parent_directory(diag, tmp_path):
    diag.findings["diagnosis"] = {"case": "CASE_LOGIC_ZERO", "detail": "zero"}
    out_file = tmp_path / "reports" / "nested" / "diagnostic_report.json"

    diag.save_report(str(out_file))

    assert out_file.exists()
    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert data["diagnosis"]["case"] == "CASE_LOGIC_ZERO"


def test_analyze_treats_bool_output_as_complex_type(diag):
    responses = {
        "HMI_Speed_SP": fake_response("Success", 30),
        "Local:3:O.Ch0Data": fake_response("Success", True),
    }
    diag.comm.Read.side_effect = lambda tag: responses[tag]

    diag.analyze("Local:3:O.Ch0Data", "HMI_Speed_SP")

    assert diag.findings["diagnosis"]["case"] == "COMPLEX_TYPE"


def test_analyze_handles_non_numeric_hmi_value_safely(diag):
    responses = {
        "HMI_Speed_SP": fake_response("Success", {"raw": 30}),
        "Local:3:O.Ch0Data": fake_response("Success", 32767),
    }
    diag.comm.Read.side_effect = lambda tag: responses[tag]

    diag.analyze("Local:3:O.Ch0Data", "HMI_Speed_SP")

    assert diag.findings["diagnosis"]["case"] == "NEEDS_INTERPRETATION"


def test_main_help_exits_zero_without_pylogix(monkeypatch, capsys):
    monkeypatch.setattr(pd, "PLC", None)
    monkeypatch.setattr(sys, "argv", ["plc_diagnostic.py", "--help"])

    with pytest.raises(SystemExit) as exc:
        pd.main()

    assert exc.value.code == 0
    assert "--ip" in capsys.readouterr().out


def test_main_exits_nonzero_on_failed_connect(monkeypatch):
    monkeypatch.setattr(pd, "PLC", None)
    monkeypatch.setattr(sys, "argv", ["plc_diagnostic.py", "--ip", "10.0.0.5"])

    with pytest.raises(SystemExit) as exc:
        pd.main()

    assert exc.value.code == 1


def test_main_scan_diagnose_writes_report_and_disconnects(monkeypatch, tmp_path):
    fake_comm = MagicMock()
    fake_comm.GetDeviceProperties.return_value = fake_response("Success", fake_device())
    fake_comm.GetModuleProperties.return_value = fake_response("Success", fake_module("1734-OE2C"))
    fake_comm.GetTagList.return_value = fake_response(
        "Success", [fake_tag("Local:3:O.Ch0Data"), fake_tag("HMI_Speed_SP")]
    )
    fake_comm.Read.side_effect = lambda tag: (
        fake_response("Success", 30) if tag == "HMI_Speed_SP" else fake_response("Success", 32767)
    )
    monkeypatch.setattr(pd, "PLC", MagicMock(return_value=fake_comm))

    report_path = tmp_path / "reports" / "cli_report.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "plc_diagnostic.py",
            "--ip",
            "10.0.0.5",
            "--scan",
            "--diagnose",
            "--ao-tag",
            "Local:3:O.Ch0Data",
            "--hmi-tag",
            "HMI_Speed_SP",
            "--report",
            str(report_path),
        ],
    )

    pd.main()

    assert report_path.exists()
    data = json.loads(report_path.read_text(encoding="utf-8"))
    assert data["diagnosis"]["case"] == "CASE_C_SCALING"
    fake_comm.Close.assert_called_once()
