import asyncio
import contextlib

import pytest
from asgiref.sync import sync_to_async
from django.db import connections


@pytest.fixture(autouse=True)
def _close_db_connections_after_test():
    """Ensure no test leaves idle ORM connections open on the main thread."""
    yield
    connections.close_all()


@pytest.fixture(scope="session", autouse=True)
def _close_async_executor_db_connections(django_db_setup):
    """Close ORM connections on asgiref's thread-sensitive executor before DB teardown."""
    yield
    connections.close_all()
    with contextlib.suppress(RuntimeError):
        asyncio.run(sync_to_async(connections.close_all, thread_sensitive=True)())
