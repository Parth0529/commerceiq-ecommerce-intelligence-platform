import pytest

from commerceiq.analytics import completed, load, selection


@pytest.fixture(scope="session")
def facts():
    return load()


@pytest.fixture(scope="session")
def window(facts):
    return selection(facts[0])


@pytest.fixture(scope="session")
def delivered(window):
    return completed(window)
