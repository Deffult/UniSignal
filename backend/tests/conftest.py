from datetime import datetime, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from app.main import create_app


class FakeClock:
    def __init__(self, now=datetime(2026, 3, 2, 12, 0, 0)):
        self.now = now

    def __call__(self):
        return self.now

    def advance(self, **kw):
        self.now += timedelta(**kw)


def cid(n: int) -> str:
    return f"test-client-{n:04d}-padding"


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def make_client(clock):
    stack = []

    def _make(seed="buildings"):
        eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        c = TestClient(create_app(engine=eng, clock=clock, seed=seed))
        c.__enter__()
        stack.append(c)
        return c
    yield _make
    for c in stack:
        c.__exit__(None, None, None)


@pytest.fixture
def client(make_client):
    return make_client("buildings")


ADMIN = {"X-Admin-Token": "demo-admin-token"}


def post_report(c, n, building=1, category="wifi", text="Wi-Fi is down in the library second floor", loc=None):
    return c.post("/api/reports", json={"client_id": cid(n), "building_id": building, "category": category, "description": text, "location_detail": loc})
