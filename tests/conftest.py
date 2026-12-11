"""Make Scripts/ and BI/ importable and keep tests independent of any local .env / cloud account."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for sub in ("Scripts", "BI"):
    sys.path.insert(0, str(ROOT / sub))


@pytest.fixture
def no_cloud(monkeypatch):
    """Blank every credential. Empty strings win over python-dotenv, which never overrides existing vars."""
    for key in ("DATABRICKS_HOST", "DATABRICKS_TOKEN", "DATABRICKS_HTTP_PATH", "MYSQL_PASSWORD"):
        monkeypatch.setenv(key, "")
