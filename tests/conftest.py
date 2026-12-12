import pytest

from climatemodelea import sample_data


@pytest.fixture(scope="session")
def raw_dir(tmp_path_factory):
    return sample_data.write(tmp_path_factory.mktemp("raw"), start=1991, end=2024, seed=1)


@pytest.fixture(scope="session")
def processed(raw_dir, tmp_path_factory):
    from climatemodelea import preprocess

    out = tmp_path_factory.mktemp("data")
    preprocess.run(raw_dir, out)
    return out


@pytest.fixture(scope="session")
def trained(processed, tmp_path_factory):
    from climatemodelea import models

    out = tmp_path_factory.mktemp("models")
    _, metrics = models.run(processed, out, order=(1, 1, 1), holdout=5, horizon=3)
    return out, metrics
