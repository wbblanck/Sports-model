"""Download the TabPFN v2 weights (the forecasters refuse to run without the file and check its hash)."""
import os

os.environ.setdefault("TABPFN_NO_BROWSER", "1")

import numpy as np  # noqa: E402
from tabpfn import TabPFNRegressor  # noqa: E402
from tabpfn.constants import ModelVersion  # noqa: E402

m = TabPFNRegressor.create_default_for_version(ModelVersion.V2, device="cpu")
m.fit(np.random.rand(30, 3), np.random.rand(30))
m.predict(np.random.rand(3, 3))
