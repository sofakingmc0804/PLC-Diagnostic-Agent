"""Tests for PLCDiagnostic.get_tag_list() -- tag-name categorization.

Given the full tag list pylogix uploads from the controller, this method
buckets tag names into "likely OE2C", "likely HMI speed command", and
"likely analog-output" candidates by keyword matching. That bucketing is
pure string logic and is worth pinning down directly.
"""

from helpers import fake_response, fake_tag


def test_categorizes_tags_by_name_pattern(diag):
    tag_names = [
        "OE2C_Output",          # matches OE2C keyword -> oe2c
        "Local:3:O.Ch0Data",    # matches ":O" + "CH0" -> ao candidate only
        "HMI_Speed_SP",         # matches HMI/SPEED -> hmi candidate
        "VFD_Speed_Ref",        # matches VFD -> oe2c; REF/SPEED -> hmi
        "AO_Channel1",          # matches AO_ -> oe2c (no ":O" -> not ao)
        "Local:5:I.Fault",      # unrelated -- should land in no bucket
    ]
    diag.comm.GetTagList.return_value = fake_response(
        "Success", [fake_tag(n) for n in tag_names]
    )

    tags = diag.get_tag_list()

    assert tags is not None
    result = diag.findings["tags"]
    assert result["total_count"] == 6

    assert "OE2C_Output" in result["oe2c_related"]
    assert "VFD_Speed_Ref" in result["oe2c_related"]
    assert "AO_Channel1" in result["oe2c_related"]
    assert "Local:3:O.Ch0Data" not in result["oe2c_related"]
    assert "Local:5:I.Fault" not in result["oe2c_related"]

    assert "HMI_Speed_SP" in result["hmi_candidates"]
    assert "VFD_Speed_Ref" in result["hmi_candidates"]
    assert "Local:5:I.Fault" not in result["hmi_candidates"]

    assert "Local:3:O.Ch0Data" in result["ao_candidates"]
    assert "AO_Channel1" not in result["ao_candidates"]

    assert result["all_tag_names"] == tag_names


def test_returns_none_and_leaves_findings_empty_on_upload_failure(diag):
    diag.comm.GetTagList.return_value = fake_response("Timeout", None)

    tags = diag.get_tag_list()

    assert tags is None
    assert diag.findings["tags"] == {}


def test_returns_none_when_upload_raises(diag):
    diag.comm.GetTagList.side_effect = ConnectionError("dropped mid-upload")

    tags = diag.get_tag_list()

    assert tags is None
    assert diag.findings["tags"] == {}


def test_candidate_lists_are_truncated_to_thirty(diag):
    # get_tag_list() caps each candidate bucket at 30 entries even when
    # more tags match -- verify the slicing actually happens.
    tag_names = [f"OE2C_Tag_{i}" for i in range(35)]
    diag.comm.GetTagList.return_value = fake_response(
        "Success", [fake_tag(n) for n in tag_names]
    )

    diag.get_tag_list()

    result = diag.findings["tags"]
    assert result["total_count"] == 35
    assert len(result["oe2c_related"]) == 30
    assert len(result["all_tag_names"]) == 35
