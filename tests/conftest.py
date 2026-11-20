import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def index_dir(tmp_path_factory):
    """Build a real index from synthetic postings once per test session."""
    from jobfit.build import build
    from jobfit.synthetic import write_csv

    d = tmp_path_factory.mktemp("jobfit")
    csv_path = write_csv(d / "postings.csv", n_per_role=40)
    build(csv_path, d / "artifacts", evidence_n=500)
    return d / "artifacts"


@pytest.fixture(scope="session")
def engine(index_dir):
    from jobfit.engine import Engine

    return Engine(index_dir)
