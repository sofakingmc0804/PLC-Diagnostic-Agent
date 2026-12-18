"""Tests for PLCDiagnostic.connect() / disconnect().

connect() itself does one thing: instantiate pylogix's PLC and interpret
the result of GetDeviceProperties(). We patch the PLC class the module
imported (plc_diagnostic.PLC) so no real socket is ever opened.
"""

from unittest.mock import MagicMock

from helpers import fake_device, fake_response

import plc_diagnostic as pd


def test_connect_success_populates_controller_findings(monkeypatch):
    fake_comm = MagicMock()
    fake_comm.GetDeviceProperties.return_value = fake_response(
        "Success", fake_device(product="1769-L18ER-BB1B", vendor="Rockwell Automation",
                                serial="00ABCDEF", revision="33.11")
    )
    monkeypatch.setattr(pd, "PLC", MagicMock(return_value=fake_comm))

    diag = pd.PLCDiagnostic("10.0.0.5")
    ok = diag.connect()

    assert ok is True
    ctrl = diag.findings["controller"]
    assert ctrl["product"] == "1769-L18ER-BB1B"
    assert ctrl["vendor"] == "Rockwell Automation"
    assert ctrl["serial"] == "00ABCDEF"
    assert ctrl["revision"] == "33.11"
    assert ctrl["status"] == "connected"
    assert diag.comm.IPAddress == "10.0.0.5"
    assert diag.comm.ProcessorSlot == 0


def test_connect_failure_status_is_recorded(monkeypatch):
    fake_comm = MagicMock()
    fake_comm.GetDeviceProperties.return_value = fake_response("Connection failed", None)
    monkeypatch.setattr(pd, "PLC", MagicMock(return_value=fake_comm))

    diag = pd.PLCDiagnostic("10.0.0.5")
    ok = diag.connect()

    assert ok is False
    assert diag.findings["controller"]["status"] == "failed: Connection failed"


def test_connect_exception_is_caught_and_recorded(monkeypatch):
    fake_comm = MagicMock()
    fake_comm.GetDeviceProperties.side_effect = RuntimeError("socket timeout")
    monkeypatch.setattr(pd, "PLC", MagicMock(return_value=fake_comm))

    diag = pd.PLCDiagnostic("10.0.0.5")
    ok = diag.connect()

    assert ok is False
    assert diag.findings["controller"]["status"] == "exception: socket timeout"


def test_disconnect_closes_an_open_connection(diag):
    diag.disconnect()

    diag.comm.Close.assert_called_once()


def test_disconnect_is_a_no_op_without_a_connection():
    diag = pd.PLCDiagnostic("10.0.0.5")  # comm is None until connect() runs

    diag.disconnect()  # must not raise
