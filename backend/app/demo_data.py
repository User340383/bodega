"""Synthetic demonstration dataset for the live demo and acceptance testing, with a safe reset.
Never runs at application startup and has no HTTP endpoint.

    python -m app.demo_data seed                                   # add what is missing
    python -m app.demo_data reset --confirm-owner <OWNER_ID>       # delete the demo rows, then seed

The dataset follows today's date, so it stays useful whenever the demo happens: 14 logged dates
ending yesterday (the 28-day window and 7-day estimates of M3 5.5) and one pending draft for
today. Expected dashboard, with 14 logged dates:
    Bread   2/day, then 4/day   -> UP,     average 4,    suggested stock 28
    Milk    2.5/day             -> STABLE, average 2.5,  suggested stock 18
    Eggs    3/day, then 1/day   -> DOWN,   average 1,    suggested stock 7
    Rice    1.25/day            -> STABLE, average 1.25, suggested stock 9 (decimal quantities)

Every demo submission has a fixed ID derived from the owner, the date and DEMO_NAMESPACE. Seeding
skips IDs that already exist, so repeating it never duplicates sales. The reset deletes only
those IDs, in one transaction, through RecordRepository; sales typed by people during
acceptance testing, and anything else, are never touched. It requires --confirm-owner to repeat
the configured OWNER_ID, and refuses, deleting nothing, while a capture is still being read.
"""
import argparse
import sys
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid5

from fastapi import HTTPException

from . import repository
from .clock import SystemClock

DEMO_NAMESPACE = UUID("6d9c0c4e-3f0a-5b7e-9a51-0b0de6a0d3e0")
LOGGED_DATES = 14
# Demo IDs are searched this far back, so a dataset seeded on an earlier day is still removed.
RESET_LOOKBACK_DAYS = 400
ITEMS = (  # name, unit price, quantity on the older 7 dates, quantity on the latest 7 dates
    ("Bread", "1.50", "2", "4"),
    ("Milk", "1.20", "2.5", "2.5"),
    ("Eggs", "2.25", "3", "1"),
    ("Rice", "0.90", "1.25", "1.25"),
)
DRAFT = {"version": 1, "lines": [
    {"lineId": 1, "itemName": "Bread", "quantity": 5, "unitPrice": "1.50",
     "bands": {"itemName": "HIGH", "quantity": "HIGH", "unitPrice": "MEDIUM"}},
    {"lineId": 2, "itemName": "Coffee", "quantity": 2, "unitPrice": "3.75",
     "bands": {"itemName": "MEDIUM", "quantity": "LOW", "unitPrice": "HIGH"}},
]}


@dataclass(frozen=True)
class DemoLine:
    itemName: str
    quantity: Decimal
    unitPrice: Decimal


def demo_id(sale_date: date, kind: str) -> UUID:
    return uuid5(DEMO_NAMESPACE, f"{repository.owner_id()}:{kind}:{sale_date.isoformat()}")


def sales_dates(today: date) -> list[date]:
    """The 14 dates before today, oldest first."""
    return [today - timedelta(days=back) for back in range(LOGGED_DATES, 0, -1)]


def seed(today: date | None = None) -> dict:
    """Add whatever part of the demo dataset is missing. Returns what was created."""
    today = today or SystemClock().today()
    created = {"salesDates": 0, "drafts": 0}
    for position, sale_date in enumerate(sales_dates(today)):
        recent = position >= LOGGED_DATES - 7
        lines = [DemoLine(name, Decimal(recent_qty if recent else older_qty), Decimal(price))
                 for name, price, older_qty, recent_qty in ITEMS]
        _, new = repository.create_manual_submission(demo_id(sale_date, "sales"), sale_date, lines)
        created["salesDates"] += int(new)
    draft_id = demo_id(today, "draft")
    try:
        repository.get_submission(draft_id)
    except HTTPException:
        repository.create_submission(today, submission_id=draft_id, input_type="TEXT", draft_payload=DRAFT,
                                     masked_text="Bread 5 1.50\nCoffee 2 3.75")
        repository.update_status(draft_id, "CLASSIFYING")
        repository.update_status(draft_id, "NEEDS_VERIFICATION")
        created["drafts"] = 1
    return created


def demo_ids(today: date) -> list[UUID]:
    days = [today - timedelta(days=back) for back in range(RESET_LOOKBACK_DAYS + 1)]
    return [demo_id(day, kind) for day in days for kind in ("sales", "draft")]


def reset(confirm_owner: str, today: date | None = None) -> dict:
    """Delete the demo rows (only those), then seed again. Raises ValueError, deleting nothing,
    when confirm_owner is not the configured OWNER_ID."""
    if confirm_owner.strip().lower() != str(repository.owner_id()):
        raise ValueError("--confirm-owner must repeat the OWNER_ID this backend uses. Nothing was deleted.")
    today = today or SystemClock().today()
    records, submissions = repository.delete_submissions(demo_ids(today))
    return {"recordsDeleted": records, "submissionsDeleted": submissions, **seed(today)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.demo_data", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("seed", help="add the demo dataset (idempotent)")
    reset_parser = commands.add_parser("reset", help="delete only the demo dataset, then seed it again")
    reset_parser.add_argument("--confirm-owner", required=True, metavar="OWNER_ID")
    args = parser.parse_args(argv)
    try:
        result = seed() if args.command == "seed" else reset(args.confirm_owner)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    except HTTPException as exc:
        print(exc.detail, file=sys.stderr)
        return 1
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
