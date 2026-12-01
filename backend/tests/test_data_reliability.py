"""Data reliability of BASELINE_ESTIMATES snapshot persistence (SD-03 saveBaselines, NFR-703).

repository.replace_baselines writes every snapshot of one analysis with a single batched INSERT.
These tests pin what the batched write must preserve: exact values, the one-snapshot-per-owner-
date-item rule, owner isolation, other dates, atomic rollback, and correct results under
concurrent analyses. All data is synthetic; every test runs in its own disposable schema.
"""
import threading
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

import psycopg
import pytest

from app import repository
from app.analysis import BaselineAnalyzer, snapshots
from app.database import connect

from conftest import AS_OF, logged_dates

OTHER_OWNER = '00000000-0000-4000-8000-000000000002'
COLUMNS = ("owner_id", "item_name", "item_key", "as_of_date", "window_days", "logged_days",
           "average_daily_quantity", "prior_average_daily_quantity", "trend", "suggested_restock_qty", "cover_days")


def snapshot(name, average='2.5', prior='2', trend='UP', restock=18, logged=7):
    return {"itemName": name, "itemKey": name.strip().lower(), "windowDays": 7, "loggedDays": logged,
            "averageDailyQuantity": Decimal(average), "priorAverageDailyQuantity": None if prior is None else Decimal(prior),
            "trend": trend, "suggestedRestockQty": restock}


def legacy_replace_baselines(as_of_date, items):
    """The row-by-row write that replace_baselines had before the batched INSERT, kept here only
    as the reference for the equivalence test."""
    with connect() as conn:
        repository._ensure_owner(conn)
        conn.execute("SELECT id FROM owners WHERE id=%s FOR UPDATE", (repository.owner_id(),))
        conn.execute("DELETE FROM baseline_estimates WHERE owner_id=%s AND as_of_date=%s", (repository.owner_id(), as_of_date))
        for item in items:
            conn.execute("""INSERT INTO baseline_estimates(id, owner_id, item_name, item_key, as_of_date, window_days,
                    logged_days, average_daily_quantity, prior_average_daily_quantity, trend, suggested_restock_qty)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (uuid4(), repository.owner_id(), item["itemName"], item["itemKey"], as_of_date, item["windowDays"],
                 item["loggedDays"], item["averageDailyQuantity"], item["priorAverageDailyQuantity"],
                 item["trend"], item["suggestedRestockQty"]))


def stored(as_of_date=None, owner=None):
    """Snapshot rows (without id and computed_at), sorted by owner, date and item key."""
    where, args = [], []
    if as_of_date is not None:
        where.append("as_of_date=%s")
        args.append(as_of_date)
    if owner is not None:
        where.append("owner_id=%s")
        args.append(owner)
    with connect() as conn:
        return conn.execute(f"SELECT {', '.join(COLUMNS)} FROM baseline_estimates "
                            + (f"WHERE {' AND '.join(where)} " if where else "")
                            + "ORDER BY owner_id, as_of_date, item_key", tuple(args)).fetchall()


def test_batched_write_stores_exactly_what_the_row_by_row_write_stored(db):
    items = [snapshot('Bread'), snapshot(' Milk ', average='0.333333', prior=None, trend='INSUFFICIENT_DATA', restock=3),
             snapshot('Café con leche', average='12345678.123456', prior='0', trend='STABLE', restock=86419747),
             snapshot('Eggs', average='0.000001', prior='1.5', trend='DOWN', restock=1, logged=28)]
    legacy_replace_baselines(AS_OF, items)
    expected = stored(AS_OF)
    with connect() as conn:
        conn.execute("DELETE FROM baseline_estimates")
    repository.replace_baselines(AS_OF, items)
    assert stored(AS_OF) == expected
    # Exact numeric values and NULLs survive the arrays (no float rounding, no '' for None).
    by_key = {row[2]: row for row in expected}
    assert by_key['café con leche'][6] == Decimal('12345678.123456')
    assert by_key['eggs'][6] == Decimal('0.000001')
    assert by_key['milk'][7] is None and by_key['milk'][1] == ' Milk '
    assert all(row[10] == 7 for row in expected)  # cover_days keeps its default.


def test_each_snapshot_gets_its_own_id_and_one_computed_at(db):
    repository.replace_baselines(AS_OF, [snapshot(f'Item {n}') for n in range(5)])
    with connect() as conn:
        ids, times = zip(*conn.execute("SELECT id, computed_at FROM baseline_estimates").fetchall(), strict=True)
    assert len(set(ids)) == 5 and all(isinstance(value, UUID) for value in ids)
    assert len(set(times)) == 1  # One transaction, one now().


def test_replacing_a_date_removes_items_no_longer_estimated_and_keeps_other_dates(db):
    repository.replace_baselines(AS_OF - timedelta(days=1), [snapshot('Bread', restock=10)])
    repository.replace_baselines(AS_OF, [snapshot('Bread', restock=11), snapshot('Milk', restock=12)])
    repository.replace_baselines(AS_OF, [snapshot('Bread', restock=13)])
    assert [(row[2], row[3], row[9]) for row in stored()] == [
        ('bread', AS_OF - timedelta(days=1), 10), ('bread', AS_OF, 13)]
    assert [(row['itemKey'], row['suggestedRestockQty']) for row in repository.get_latest_baselines()] == [('bread', 13)]


def test_an_empty_result_clears_only_that_date(db):
    repository.replace_baselines(AS_OF - timedelta(days=1), [snapshot('Bread')])
    repository.replace_baselines(AS_OF, [snapshot('Bread'), snapshot('Milk')])
    repository.replace_baselines(AS_OF, [])
    assert [(row[2], row[3]) for row in stored()] == [('bread', AS_OF - timedelta(days=1))]
    repository.replace_baselines(AS_OF, iter([]))  # Any iterable, including an exhausted generator.
    assert len(stored()) == 1


def test_a_large_analysis_is_written_completely(db):
    items = [snapshot(f'Item {n:04d}', average=f'{n}.{n % 1000:03d}', restock=n) for n in range(1500)]
    repository.replace_baselines(AS_OF, items)
    rows = stored(AS_OF)
    assert len(rows) == 1500
    assert [(row[2], row[6], row[9]) for row in rows] == [
        (item['itemKey'], item['averageDailyQuantity'], item['suggestedRestockQty']) for item in items]


@pytest.mark.parametrize('bad', [
    [snapshot('Bread'), snapshot('bread ')],  # Duplicate item key in one analysis: unique index.
    [snapshot('Bread'), {**snapshot('Milk'), 'itemName': ' \t '}],  # Blank label: CHECK constraint.
    [snapshot('Bread'), snapshot('Milk', prior='-1')],  # Negative prior average: CHECK constraint.
])
def test_a_failed_write_rolls_back_and_keeps_the_previous_snapshots(db, bad):
    repository.replace_baselines(AS_OF, [snapshot('Bread', restock=40), snapshot('Eggs', restock=41)])
    before = stored()
    with pytest.raises(psycopg.errors.IntegrityError):
        repository.replace_baselines(AS_OF, bad)
    assert stored() == before  # The DELETE was rolled back with the failed INSERT: no partial write.


def test_a_failure_after_the_insert_rolls_back_the_whole_replacement(db, monkeypatch):
    """A connection lost before COMMIT must not leave the date empty or half written."""
    repository.replace_baselines(AS_OF, [snapshot('Bread', restock=40)])
    before = stored()
    real_execute = psycopg.Connection.execute

    def fail_after_insert(self, query, params=None, **kwargs):
        result = real_execute(self, query, params, **kwargs)
        if 'unnest' in str(query):
            raise psycopg.OperationalError('connection lost (simulated)')
        return result

    with monkeypatch.context() as patch:
        patch.setattr(psycopg.Connection, 'execute', fail_after_insert)
        with pytest.raises(psycopg.OperationalError):
            repository.replace_baselines(AS_OF, [snapshot('Milk'), snapshot('Eggs')])
    assert stored() == before


def test_owners_never_see_or_replace_each_others_snapshots(db, monkeypatch):
    repository.replace_baselines(AS_OF, [snapshot('Bread', restock=5)])
    monkeypatch.setenv('OWNER_ID', OTHER_OWNER)
    repository.replace_baselines(AS_OF, [snapshot('Milk', restock=6)])
    repository.replace_baselines(AS_OF, [])  # Clears only the second owner's date.
    assert repository.get_latest_baselines() == []
    monkeypatch.setenv('OWNER_ID', '00000000-0000-4000-8000-000000000001')
    assert [(row['itemKey'], row['suggestedRestockQty']) for row in repository.get_latest_baselines()] == [('bread', 5)]
    assert [str(row[0]) for row in stored()] == ['00000000-0000-4000-8000-000000000001']


def test_concurrent_analyses_of_one_owner_leave_exactly_one_complete_set(db):
    """Ten writers replace the same date at once with different results. The owner lock makes them
    take turns: none fails on the unique index, and the final rows are one writer's full set."""
    writers = 10
    sets = {n: [snapshot(f'Item {i}', restock=100 * n + i) for i in range(50)] for n in range(writers)}
    barrier, errors = threading.Barrier(writers), []

    def write(n):
        try:
            barrier.wait()
            repository.replace_baselines(AS_OF, sets[n])
        except Exception as exc:  # pragma: no cover - reported by the assertion below.
            errors.append(repr(exc))

    threads = [threading.Thread(target=write, args=(n,)) for n in range(writers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    assert errors == []
    restocks = sorted(row[9] for row in stored(AS_OF))
    assert len(restocks) == 50
    winner = restocks[0] // 100
    assert restocks == [100 * winner + i for i in range(50)]  # One writer's complete set, never a mix.


def _confirm_days(days, lines):
    for day in days:
        repository.create_manual_submission(uuid4(), day, [SimpleNamespace(itemName=name, quantity=Decimal(qty), unitPrice=Decimal('1.25'))
                                                            for name, qty in lines(day)])


def test_snapshots_match_the_analysis_response_exactly(db):
    """Persisting snapshots never changes the result, and the rows are the response's estimates."""
    days = logged_dates(14)
    _confirm_days(days, lambda day: [('Bread', str(1 + day.day % 3)), ('Milk', '0.5'), ('Eggs', str(day.day % 2 + 0.25))])
    analyzer = BaselineAnalyzer()
    first = analyzer.analyze(AS_OF, save_snapshots=True)
    assert analyzer.analyze(AS_OF, save_snapshots=False) == first
    assert analyzer.analyze(AS_OF, save_snapshots=True) == first  # A rewrite changes nothing.
    expected = sorted(snapshots(first), key=lambda item: item['itemKey'])
    assert len(expected) == 3
    assert [(row[1], row[2], row[5], row[6], row[7], row[8], row[9]) for row in stored(AS_OF)] == [
        (item['itemName'], item['itemKey'], item['loggedDays'], item['averageDailyQuantity'],
         item['priorAverageDailyQuantity'], item['trend'], item['suggestedRestockQty']) for item in expected]


def test_drafts_and_deleted_sales_never_reach_the_snapshots(db):
    days = logged_dates(7)
    _confirm_days(days, lambda day: [('Bread', '2')])
    repository.create_submission(AS_OF, draft_payload={'version': 1, 'lines': [
        {'lineId': 1, 'itemName': 'Bread', 'quantity': 500, 'unitPrice': 1}]}, input_type='TEXT')
    extra = uuid4()
    repository.create_manual_submission(extra, AS_OF, [SimpleNamespace(itemName='Milk', quantity=Decimal('9'), unitPrice=Decimal('1'))])
    with_milk = BaselineAnalyzer().analyze(AS_OF, save_snapshots=True)
    assert {e.itemKey for e in with_milk.estimates} == {'bread', 'milk'}
    repository.delete_submission(extra)
    assert stored() == []  # Deleting a sale clears snapshots; the next analysis recomputes them.
    result = BaselineAnalyzer().analyze(AS_OF, save_snapshots=True)
    assert [e.itemKey for e in result.estimates] == ['bread']
    assert [(row[2], row[9]) for row in stored(AS_OF)] == [('bread', int(result.estimates[0].suggestedQty))]


def test_snapshot_retention_boundary(db):
    """purge_expired deletes snapshots whose asOfDate is before the 30-day cutoff, keeps the rest."""
    from datetime import datetime, timezone
    now = datetime(2026, 4, 30, 12, tzinfo=timezone.utc)
    cutoff = (now - timedelta(days=repository.RETENTION_DAYS)).date()
    for day in (cutoff - timedelta(days=1), cutoff, cutoff + timedelta(days=1)):
        repository.replace_baselines(day, [snapshot('Bread')])
    assert repository.purge_expired(now)['snapshotsDeleted'] == 1
    assert [row[3] for row in stored()] == [cutoff, cutoff + timedelta(days=1)]
    assert date(2026, 3, 31) == cutoff  # The boundary day itself is kept.


# Concurrent requests, as several browser retries or several backend workers would send them.
# The guarantees come from PostgreSQL locks, so they hold across processes as well as threads.
CONCURRENCY = 10


def _parallel(fn):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(CONCURRENCY) as pool:
        return list(pool.map(lambda _: fn(), range(CONCURRENCY)))


def _table_counts():
    with connect() as conn:
        return conn.execute("SELECT (SELECT count(*) FROM submissions), (SELECT count(*) FROM sales_records)").fetchone()


def test_retried_manual_entry_is_saved_once(client):
    form = {"submissionId": str(uuid4()), "saleDate": str(AS_OF - timedelta(days=1)), "lines": [
        {"itemName": "Bread", "quantity": 2, "unitPrice": 1.5}, {"itemName": "Milk", "quantity": 1, "unitPrice": 1.2}]}
    responses = _parallel(lambda: client.post('/api/v1/manual-entries', json=form))
    assert sorted(r.status_code for r in responses) == [200] * (CONCURRENCY - 1) + [201]
    assert len({tuple(r.json()['recordIds']) for r in responses}) == 1
    assert _table_counts() == (1, 2)


def test_repeated_confirmation_creates_the_rows_once(client):
    sid = repository.create_submission(AS_OF)
    repository.update_status(sid, 'CLASSIFYING')
    repository.update_status(sid, 'AI_UNAVAILABLE')
    body = {'submissionId': str(sid), 'lines': [{'itemName': 'Bread', 'quantity': 3, 'unitPrice': 1.5, 'source': 'MANUAL'}]}
    responses = _parallel(lambda: client.post('/api/v1/confirm', json=body))
    assert sorted(r.status_code for r in responses) == [200] * (CONCURRENCY - 1) + [201]
    assert len({tuple(r.json()['recordIds']) for r in responses}) == 1
    assert _table_counts() == (1, 1)


def test_concurrent_deletes_delete_once_and_remove_the_photo(client):
    from app.main import app
    from app.storage import InMemoryObjectStorage, get_object_storage
    store = InMemoryObjectStorage()
    app.dependency_overrides[get_object_storage] = lambda: store
    key = store.put_object(b'jpeg', 'image/jpeg')
    sid = repository.create_submission(AS_OF, image_key=key, input_type='IMAGE')
    repository.update_status(sid, 'CLASSIFYING')
    repository.update_status(sid, 'AI_UNAVAILABLE')
    responses = _parallel(lambda: client.delete(f'/api/v1/submissions/{sid}'))
    assert sorted(r.status_code for r in responses) == [204] + [404] * (CONCURRENCY - 1)
    assert _table_counts() == (0, 0)
    assert key not in store.objects and repository.queued_image_count() == 0


def test_confirm_racing_a_delete_never_leaves_orphan_rows(client):
    for _ in range(5):
        sid = repository.create_submission(AS_OF)
        repository.update_status(sid, 'CLASSIFYING')
        repository.update_status(sid, 'AI_UNAVAILABLE')
        body = {'submissionId': str(sid), 'lines': [{'itemName': 'Tea', 'quantity': 1, 'unitPrice': 2, 'source': 'MANUAL'}]}
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(2) as pool:
            confirm = pool.submit(client.post, '/api/v1/confirm', json=body)
            delete = pool.submit(client.delete, f'/api/v1/submissions/{sid}')
            confirm_status, delete_status = confirm.result().status_code, delete.result().status_code
        assert delete_status == 204 and confirm_status in (201, 404)  # Confirmed then deleted, or deleted first.
        assert _table_counts() == (0, 0)  # Never a sales row without its submission, or a half delete.
