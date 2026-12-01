"""Demo dataset and its safe reset (app/demo_data.py). Synthetic data only."""
from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app import demo_data, repository
from app.analysis import BaselineAnalyzer
from app.database import connect

from conftest import AS_OF

OWNER = '00000000-0000-4000-8000-000000000001'


def counts():
    with connect() as conn:
        return conn.execute("""SELECT (SELECT count(*) FROM submissions), (SELECT count(*) FROM sales_records),
            (SELECT count(*) FROM submissions WHERE status='NEEDS_VERIFICATION')""").fetchone()


def test_seed_gives_predictable_up_stable_and_down_results(db):
    assert demo_data.seed(AS_OF) == {"salesDates": 14, "drafts": 1}
    assert counts() == (15, 56, 1)
    result = BaselineAnalyzer().analyze(AS_OF)  # The draft for today is not a logged date.
    estimates = {e.itemName: (e.trend, str(e.currentAverage), str(e.suggestedQty)) for e in result.estimates}
    assert result.loggedDays == 14
    assert estimates == {"Bread": ("UP", "4", "28"), "Milk": ("STABLE", "2.5", "18"),
                         "Eggs": ("DOWN", "1", "7"), "Rice": ("STABLE", "1.25", "9")}


def test_seed_is_idempotent_and_the_draft_opens_for_review(db):
    demo_data.seed(AS_OF)
    assert demo_data.seed(AS_OF) == {"salesDates": 0, "drafts": 0}
    assert counts() == (15, 56, 1)
    draft = repository.get_submission(demo_data.demo_id(AS_OF, "draft"))
    assert (draft["status"], [line["itemName"] for line in draft["lines"]]) == ("NEEDS_VERIFICATION", ["Bread", "Coffee"])


def test_reset_requires_the_owner_id_and_deletes_nothing_otherwise(db):
    demo_data.seed(AS_OF)
    for wrong in ("", "yes", "00000000-0000-4000-8000-000000000002"):
        with pytest.raises(ValueError, match="Nothing was deleted"):
            demo_data.reset(wrong, AS_OF)
    assert counts() == (15, 56, 1)


def test_reset_removes_only_the_demo_rows_even_after_the_date_moved(db):
    demo_data.seed(AS_OF - timedelta(days=3))  # Seeded for an earlier rehearsal.
    own = uuid4()  # A sale typed by an acceptance-test participant: must survive.
    repository.create_manual_submission(own, AS_OF - timedelta(days=2), [
        SimpleNamespace(itemName="Soap", quantity=Decimal("1"), unitPrice=Decimal("2"))])
    with connect() as conn:  # Unrelated queued work.
        conn.execute("INSERT INTO image_deletion_jobs(image_key) VALUES ('images/unrelated.jpg')")
    result = demo_data.reset(f"  {OWNER.upper()} ", AS_OF)
    assert (result["recordsDeleted"], result["submissionsDeleted"]) == (56, 15)
    assert (result["salesDates"], result["drafts"]) == (14, 1)
    assert counts() == (16, 57, 1)
    assert repository.get_submission(own)["status"] == "CONFIRMED"
    dates = {row["saleDate"] for row in repository.get_confirmed_sales_between(AS_OF - timedelta(days=30), AS_OF)}
    assert min(dates) == AS_OF - timedelta(days=14) and max(dates) == AS_OF - timedelta(days=1)
    assert repository.queued_image_count() == 1  # Unrelated work is left alone.


def test_reset_refuses_while_a_demo_capture_is_being_read(db):
    demo_data.seed(AS_OF)
    with connect() as conn:
        conn.execute("DELETE FROM submissions WHERE id=%s", (demo_data.demo_id(AS_OF, "draft"),))
    repository.create_submission(AS_OF, submission_id=demo_data.demo_id(AS_OF, "draft"))  # UPLOADED.
    with pytest.raises(HTTPException) as caught:
        demo_data.reset(OWNER, AS_OF)
    assert caught.value.status_code == 409
    assert counts()[1] == 56  # Nothing was deleted.


def test_delete_submissions_ignores_missing_and_foreign_ids(db, monkeypatch):
    assert repository.delete_submissions([uuid4()]) == (0, 0)
    mine = uuid4()
    repository.create_manual_submission(mine, AS_OF, [SimpleNamespace(itemName="Tea", quantity=Decimal("2"), unitPrice=Decimal("1"))])
    monkeypatch.setenv("OWNER_ID", "00000000-0000-4000-8000-000000000002")
    assert repository.delete_submissions([mine]) == (0, 0)  # Another owner's ID is never touched.
    monkeypatch.setenv("OWNER_ID", OWNER)
    assert repository.delete_submissions([mine, uuid4()]) == (1, 1)


def test_command_line(db, monkeypatch, capsys):
    monkeypatch.setattr(demo_data.SystemClock, "today", lambda self: AS_OF)
    assert demo_data.main(["seed"]) == 0
    assert "'salesDates': 14" in capsys.readouterr().out
    assert demo_data.main(["reset", "--confirm-owner", "someone-else"]) == 2
    assert "Nothing was deleted" in capsys.readouterr().err
    assert demo_data.main(["reset", "--confirm-owner", OWNER]) == 0
    assert "'recordsDeleted': 56" in capsys.readouterr().out
    with connect() as conn:
        conn.execute("DELETE FROM submissions WHERE id=%s", (demo_data.demo_id(AS_OF, "draft"),))
    repository.create_submission(AS_OF, submission_id=demo_data.demo_id(AS_OF, "draft"))  # Being read.
    assert demo_data.main(["reset", "--confirm-owner", OWNER]) == 1
    assert "still being read" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        demo_data.main(["reset"])  # --confirm-owner is required.
