import sys
from pathlib import Path

# plc_diagnostic.py lives at the project root, one level up from tests/.
# It isn't packaged, so put the root on sys.path to import it directly.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from unittest.mock import MagicMock

import pytest

import plc_diagnostic as pd


@pytest.fixture
def diag():
    """A PLCDiagnostic instance with comm swapped for a bare MagicMock.

    connect() is deliberately never called here, so no real pylogix /
    EtherNet-IP traffic happens. Tests configure diag.comm's methods
    (Read, GetTagList, GetModuleProperties, ...) directly to exercise the
    pure diagnosis/categorization/formatting logic in isolation.
    """
    d = pd.PLCDiagnostic("10.0.0.1", slot=0)
    d.comm = MagicMock()
    return d
