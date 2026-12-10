"""Shared test setup.

pytest imports conftest.py before any test module, so this runs before the
demo API is imported. Disabling the SDK here stops the test suite from starting
a real background flusher that tries to reach a collector which is not running.
"""

import os

os.environ.setdefault("APIATTIC_ENABLED", "0")
