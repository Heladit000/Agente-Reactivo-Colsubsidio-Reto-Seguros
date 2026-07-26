from unittest.mock import AsyncMock, MagicMock

import pytest


def _make_mock_pool_conn():
    conn = AsyncMock()
    acquire_ctx = MagicMock()
    acquire_ctx.__aenter__ = AsyncMock(return_value=conn)
    acquire_ctx.__aexit__ = AsyncMock(return_value=None)

    pool = AsyncMock()
    pool.acquire = MagicMock(return_value=acquire_ctx)
    return pool, conn


@pytest.fixture
def mock_pool_and_conn():
    pool, conn = _make_mock_pool_conn()
    return pool, conn


@pytest.fixture
def mock_pool():
    pool, _ = _make_mock_pool_conn()
    return pool


@pytest.fixture
def mock_llm():
    client = AsyncMock()
    return client


@pytest.fixture
def mock_api():
    api = AsyncMock()
    return api


@pytest.fixture
def sample_user_id():
    return "11111111-1111-1111-1111-111111111111"
