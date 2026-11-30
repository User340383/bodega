"""Access control on every protected API endpoint (COMP 425 Testing Expectations, Milestone 5 items 4
and 8: every main endpoint with its authentication errors, and an access-control test).

Bodega has one role, the owner, authenticated by the access code (M3 8.3). Every /api/v1 endpoint
must answer 401 with the error envelope to a missing or wrong code, before validation, and a
refused request must change nothing: no record saved, confirmed or deleted.
"""
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from app import repository, security
from app.database import connect
from app.main import app
from conftest import AS_OF

SID = '10000000-0000-4000-8000-000000000003'
ENDPOINTS = [
    ('get', '/api/v1/sales', {}),
    ('get', '/api/v1/analysis', {}),
    ('post', '/api/v1/guidance', {'json': {}}),
    ('post', '/api/v1/extract', {'data': {'saleDate': AS_OF.isoformat(), 'text': 'Bread 3 1.50'}}),
    ('post', '/api/v1/confirm', {'json': {'submissionId': SID, 'lines': []}}),
    ('post', '/api/v1/manual-entries', {'json': {'submissionId': SID, 'saleDate': AS_OF.isoformat(),
                                                 'lines': [{'itemName': 'Bread', 'quantity': 1, 'unitPrice': 1}]}}),
    ('get', '/api/v1/submissions', {}),
    ('get', f'/api/v1/submissions/{SID}', {}),
    ('delete', f'/api/v1/submissions/{SID}', {}),
    ('post', '/api/v1/data/delete-all', {'json': {'confirmation': 'DELETE'}}),
]


def counts():
    with connect() as conn:
        return conn.execute("""SELECT (SELECT count(*) FROM submissions), (SELECT count(*) FROM sales_records),
            (SELECT count(*) FROM submissions WHERE status='CONFIRMED')""").fetchone()


@pytest.fixture(autouse=True)
def fresh_limiter():
    """Each case starts from a fresh failed-attempt limiter (10 failures give 429, not 401) and
    leaves none of its failures behind for later test modules."""
    app.state.access_limiter = security.FailedAttemptLimiter()
    yield
    app.state.access_limiter = security.FailedAttemptLimiter()


@pytest.fixture
def stored(client):
    """One confirmed manual entry and one open draft, so a refused write or delete would show."""
    repository.create_manual_submission(uuid4(), AS_OF, [SimpleNamespace(itemName='Milk', quantity=2, unitPrice=1)])
    draft = repository.create_submission(AS_OF, submission_id=UUID(SID))
    repository.update_status(draft, 'CLASSIFYING')
    repository.update_status(draft, 'AI_UNAVAILABLE')
    return counts()


@pytest.mark.parametrize('method,path,kwargs', ENDPOINTS, ids=[f'{m.upper()} {p}' for m, p, _ in ENDPOINTS])
@pytest.mark.parametrize('authorization', [None, 'Bearer wrong-code', 'Basic dGVzdC1jb2Rl', 'Bearer '])
def test_every_endpoint_refuses_a_missing_or_wrong_code_and_changes_nothing(client, stored, method, path, kwargs, authorization):
    client.headers.pop('Authorization', None)
    headers = {'Authorization': authorization} if authorization is not None else {}
    response = getattr(client, method)(path, headers=headers, **kwargs)
    assert response.status_code == 401
    assert response.json()['error']['code'] == 'UNAUTHORIZED'
    assert 'test-code' not in response.text  # The configured code is never echoed.
    assert counts() == stored


def test_the_right_code_reaches_the_same_endpoints(client, stored):
    """Control: with the right code the same draft is readable and deletable."""
    assert client.get(f'/api/v1/submissions/{SID}').status_code == 200
    assert client.delete(f'/api/v1/submissions/{SID}').status_code == 204
    assert counts() == (stored[0] - 1, stored[1], stored[2])
