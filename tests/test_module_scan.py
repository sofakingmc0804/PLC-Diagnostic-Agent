"""Tests for PLCDiagnostic.scan_point_io() -- POINT I/O module detection.

Exercises the slot-by-slot module inventory and the "is this module the
OE2C" name-matching logic, with empty slots and a slot query that raises
mixed in, none of which should crash the scan.
"""

from helpers import fake_module, fake_response


def test_detects_oe2c_module_by_name(diag):
    modules_by_slot = {
        0: fake_response("Success", fake_module("1734-AENT", product_type="Communications Adapter")),
        1: fake_response("Success", fake_module("1734-OE2C", product_type="Analog Output")),
    }

    def get_module_properties(slot):
        return modules_by_slot.get(slot, fake_response("No Response", None))

    diag.comm.GetModuleProperties.side_effect = get_module_properties

    oe2c_slot = diag.scan_point_io(adapter_slot=0, max_slots=4)

    assert oe2c_slot == 1
    assert diag.findings["oe2c_analysis"]["slot"] == 1
    assert set(diag.findings["modules"].keys()) == {0, 1}
    assert diag.findings["modules"][1]["name"] == "1734-OE2C"


def test_no_oe2c_found_leaves_slot_unset(diag):
    diag.comm.GetModuleProperties.return_value = fake_response(
        "Success", fake_module("1734-IB8", product_type="Digital Input")
    )

    oe2c_slot = diag.scan_point_io(adapter_slot=0, max_slots=2)

    assert oe2c_slot is None
    assert "slot" not in diag.findings["oe2c_analysis"]
    assert len(diag.findings["modules"]) == 2


def test_empty_rack_reports_no_modules(diag):
    diag.comm.GetModuleProperties.return_value = fake_response("No Response", None)

    oe2c_slot = diag.scan_point_io(adapter_slot=0, max_slots=3)

    assert oe2c_slot is None
    assert diag.findings["modules"] == {}


def test_a_slot_query_exception_does_not_abort_the_scan(diag):
    def get_module_properties(slot):
        if slot == 1:
            raise TimeoutError("no response")
        return fake_response("Success", fake_module("1734-OE2C"))

    diag.comm.GetModuleProperties.side_effect = get_module_properties

    oe2c_slot = diag.scan_point_io(adapter_slot=0, max_slots=3)

    # Slot 1 blew up and is skipped; slots 0 and 2 still get recorded.
    # When multiple slots match "OE2C" the scan keeps the last one seen,
    # so slot 2 wins here -- pin that down as documented behavior.
    assert oe2c_slot == 2
    assert 1 not in diag.findings["modules"]
    assert len(diag.findings["modules"]) == 2
