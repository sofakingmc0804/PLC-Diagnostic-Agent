"""Shared test doubles for stubbing pylogix responses.

Every pylogix call used by plc_diagnostic.py (Read, GetDeviceProperties,
GetModuleProperties, GetTagList) returns an object with a `.Status` string
("Success" or an error message) and a `.Value` payload. These helpers build
lightweight stand-ins so tests never touch a real PLC or network socket.
"""

from types import SimpleNamespace


def fake_response(status="Success", value=None):
    """Stand-in for a pylogix response object (e.g. from comm.Read())."""
    return SimpleNamespace(Status=status, Value=value)


def fake_tag(name):
    """Stand-in for one entry in the list comm.GetTagList() returns."""
    return SimpleNamespace(TagName=name)


def fake_device(product="1769-L18ER-BB1B", vendor="Rockwell Automation",
                 serial="00ABCDEF", revision="33.11"):
    """Stand-in for the .Value of a GetDeviceProperties() response."""
    return SimpleNamespace(ProductName=product, Vendor=vendor,
                            SerialNumber=serial, Revision=revision)


def fake_module(product, vendor="Rockwell Automation",
                 product_type="Analog Output", revision="3.1"):
    """Stand-in for the .Value of a GetModuleProperties() response."""
    return SimpleNamespace(ProductName=product, Vendor=vendor,
                            ProductType=product_type, Revision=revision)
