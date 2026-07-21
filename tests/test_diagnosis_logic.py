"""Tests for PLCDiagnostic.analyze() -- the core diagnosis-case logic.

This is the highest-value part of the module to unit test: given an HMI
speed-command value and an OE2C analog-output value, analyze() decides
which of several named failure cases applies. None of this depends on
hardware -- it's pure comparison logic once the two tag reads come back.
"""

from helpers import fake_response


def _wire_reads(diag, hmi_tag, hmi_value, ao_tag, ao_value,
                 hmi_status="Success", ao_status="Success"):
    """Make diag.comm.Read(tag) return canned values keyed by tag name."""
    responses = {
        hmi_tag: fake_response(hmi_status, hmi_value),
        ao_tag: fake_response(ao_status, ao_value),
    }
    diag.comm.Read.side_effect = lambda tag: responses[tag]


def test_case_logic_zero_when_output_is_zero_but_hmi_is_not(diag):
    _wire_reads(diag, "HMI_Speed_SP", 45, "Local:3:O.Ch0Data", 0)

    diag.analyze("Local:3:O.Ch0Data", "HMI_Speed_SP")

    assert diag.findings["diagnosis"]["case"] == "CASE_LOGIC_ZERO"
    assert "not writing" in diag.findings["diagnosis"]["detail"]


def test_case_c_scaling_when_output_near_max_but_hmi_is_low(diag):
    _wire_reads(diag, "HMI_Speed_SP", 30, "Local:3:O.Ch0Data", 32767)

    diag.analyze("Local:3:O.Ch0Data", "HMI_Speed_SP")

    diagnosis = diag.findings["diagnosis"]
    assert diagnosis["case"] == "CASE_C_SCALING"
    assert "scaling" in diagnosis["detail"].lower()


def test_case_correct_high_when_both_near_max(diag):
    _wire_reads(diag, "HMI_Speed_SP", 98, "Local:3:O.Ch0Data", 32767)

    diag.analyze("Local:3:O.Ch0Data", "HMI_Speed_SP")

    assert diag.findings["diagnosis"]["case"] == "CASE_CORRECT_HIGH"


def test_needs_interpretation_for_a_mid_range_pair(diag):
    _wire_reads(diag, "HMI_Speed_SP", 50, "Local:3:O.Ch0Data", 16000)

    diag.analyze("Local:3:O.Ch0Data", "HMI_Speed_SP")

    assert diag.findings["diagnosis"]["case"] == "NEEDS_INTERPRETATION"


def test_needs_interpretation_when_both_are_zero(diag):
    # ao_val == 0 only trips CASE_LOGIC_ZERO when hmi_val != 0. When both
    # are zero, current behavior falls through to NEEDS_INTERPRETATION --
    # pin that down explicitly so a future change to this branch is a
    # deliberate decision, not an accident.
    _wire_reads(diag, "HMI_Speed_SP", 0, "Local:3:O.Ch0Data", 0)

    diag.analyze("Local:3:O.Ch0Data", "HMI_Speed_SP")

    assert diag.findings["diagnosis"]["case"] == "NEEDS_INTERPRETATION"


def test_complex_type_when_output_value_is_not_numeric(diag):
    # Some OE2C tags are structures rather than a plain number/int.
    _wire_reads(diag, "HMI_Speed_SP", 30, "Local:3:O.Ch0Data", {"Ch0Data": 32767})

    diag.analyze("Local:3:O.Ch0Data", "HMI_Speed_SP")

    assert diag.findings["diagnosis"]["case"] == "COMPLEX_TYPE"


def test_no_diagnosis_recorded_without_both_tag_names(diag):
    # analyze() with no tag names just prints guidance; it must not
    # touch comm.Read or populate a diagnosis.
    diag.analyze(oe2c_output_tag=None, hmi_speed_tag=None)

    diag.comm.Read.assert_not_called()
    assert diag.findings["diagnosis"] == {}


def test_no_diagnosis_recorded_when_a_read_fails(diag):
    # If either tag read fails, hmi_val/ao_val is None and the diagnosis
    # branch must be skipped entirely -- but the raw tag/value pairs are
    # still recorded for the report.
    _wire_reads(diag, "HMI_Speed_SP", 30, "Local:3:O.Ch0Data", None,
                ao_status="Path segment error")

    diag.analyze("Local:3:O.Ch0Data", "HMI_Speed_SP")

    assert diag.findings["diagnosis"] == {}
    oe2c = diag.findings["oe2c_analysis"]
    assert oe2c["hmi_value"] == 30
    assert oe2c["ao_value"] is None
