"""Guidance benchmark for NFR-753: of the guidance the provider words, at least 80% is displayable,
and no ungrounded wording is ever displayed.

    python -m benchmarks.guidance_benchmark [--provider claude|mock] [--trials 20]

Protocol (reproducible, synthetic data only), following NFR-753 in Milestone 2: "Across 20
benchmark sales histories with eligible items, 0 displayed guidance texts shall name an item or
state a quantity not present in the request, and at least 80% of guidance requests shall produce
guidance that passes the check and is displayed."
- SCENARIOS are 20 fixed sales histories, each with eligible items, covering what the wording must
  get right: each trend (UP, DOWN, STABLE and no trend yet), the exact +/-10% thresholds, exactly 7
  logged days, irregular dates, repeating and small fractional averages, an item with no prior
  sales, an item that stopped selling, capitalization variants of one item, more items than the
  150-word budget holds, labels with digits and accents, and the largest allowed quantities.
- --trials defaults to 20: one guidance request per benchmark history. A larger number cycles
  through the histories again (useful for repeat runs; NFR-753 itself is the 20-history run).
- Each request goes through the production path without a database: build_analysis ->
  GuidanceEngine (provider call, grounding, NFR-734 readability) -> the response the dashboard shows.
- "Displayable" means the response shows the provider's wording (source AI_WORDED).
- Independent of the engine, every displayed AI wording is re-checked: grounding is run again on
  the displayed text, and every displayed figure must equal the analysis. Any failure counts as
  ungrounded wording displayed, which must be 0.

--provider claude needs AI_API_KEY and makes billed API calls (one per trial); only item names and
calculated figures leave the machine (NFR-713). The displayed messages are printed so that a
person can also review them: the closed-vocabulary check reduces, but cannot remove, the chance of
allowed words arranged misleadingly (docs/DIUSHEN_IMPLEMENTATION.md).
"""
import argparse
import json
import os
import sys
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal

from app.analysis import AnalysisResponse, build_analysis
from app.grounding import check_grounding
from app.guidance import GuidanceEngine, GuidanceResponse, guidance_evidence, select_for_guidance
from app.llm import (DEFAULT_GUIDANCE_MODEL, ClaudeLLMService, MockLLMService, ProviderInvalidOutput,
                     ProviderNotConfigured, ProviderRefused)

# Exceptions whose message is a fixed reason written in app/llm.py (never provider output).
_OWN_REASONS = (ProviderInvalidOutput, ProviderRefused, ProviderNotConfigured)


class _RecordingProvider:
    """Passes each call through and remembers why a call failed, so the benchmark can tell a
    truncated reply (max_tokens) from a refusal or a missing tool call. The engine itself reports
    all of them as PROVIDER_FAILURE. Only our own fixed reasons are kept; for any other exception
    (SDK, network) only its type is recorded."""

    def __init__(self, inner):
        self.inner, self.name, self.failures = inner, inner.name, Counter()

    def generate(self, request):
        try:
            return self.inner.generate(request)
        except Exception as exc:
            reason = f"{type(exc).__name__}: {exc}" if isinstance(exc, _OWN_REASONS) and str(exc) else type(exc).__name__
            self.failures[reason] += 1
            raise

DISPLAYABLE_TARGET = 0.8
AS_OF = date(2026, 4, 30)
START = AS_OF - timedelta(days=27)


def _history(days: int, items: dict, *, step: int = 1) -> AnalysisResponse:
    """items maps a label to (earlier quantity, recent quantity); the latest 7 logged days are recent."""
    dates = [AS_OF - timedelta(days=step * index) for index in reversed(range(days))]
    records = [{"saleDate": day, "itemName": name, "quantity": Decimal(recent if position >= days - 7 else earlier)}
               for position, day in enumerate(dates)
               for name, (earlier, recent) in items.items() if (recent if position >= days - 7 else earlier) != "0"]
    return build_analysis(records, AS_OF, START)


SCENARIOS = {
    "worked example: UP and STABLE": lambda: _history(14, {"Bread": ("2", "4"), "Milk": ("2.5", "2.5")}),
    "single item DOWN": lambda: _history(14, {"Eggs": ("3", "1")}),
    "estimate only, no trend yet": lambda: _history(9, {"Rice": ("2", "2"), "Beans": ("1", "1.5")}),
    "repeating averages": lambda: _history(14, {"Soap": ("1", "1.43"), "Oil": ("0.33", "0.75")}),
    "no prior sales (UP without a percentage)": lambda: _history(14, {"Bread": ("1", "1"), "Juice": ("0", "3")}),
    "stopped selling (suggested 0)": lambda: _history(14, {"Bread": ("2", "2"), "Candles": ("2", "0")}),
    "five items, mixed trends": lambda: _history(14, {"Bread": ("2", "4"), "Milk": ("3", "3"), "Eggs": ("6", "2"),
                                                     "Rice": ("1", "1.05"), "Sugar": ("4", "5")}),
    "more items than 150 words hold": lambda: _history(14, {f"Item {n}": (str(n), str(n + 1)) for n in range(1, 9)}),
    "labels with digits and accents": lambda: _history(14, {"Coke 2L": ("3", "5"), "Café molido": ("1", "1")}, step=2),
    "largest allowed quantities": lambda: _history(14, {"Flour (lb)": ("99999.99", "99999.99")}),
    "exactly 7 logged days": lambda: _history(7, {"Tortillas": ("3", "3"), "Cheese": ("1", "0.5")}),
    "exactly +10% is STABLE": lambda: _history(14, {"Bread": ("10", "11")}),
    "just past -10% is DOWN": lambda: _history(14, {"Milk": ("10", "8.99")}),
    "irregular logged dates": lambda: _history(14, {"Rice": ("2", "3"), "Beans": ("4", "4")}, step=2),
    "small fractional quantities": lambda: _history(14, {"Saffron (g)": ("0.25", "0.5"), "Yeast": ("0.1", "0.1")}),
    "two items rising": lambda: _history(14, {"Soda": ("5", "9"), "Chips": ("2", "3")}),
    "three items steady": lambda: _history(14, {"Bread": ("4", "4"), "Milk": ("2", "2.1"), "Eggs": ("6", "6")}),
    "capitalization variants of one item": lambda: build_analysis(
        [{"saleDate": AS_OF - timedelta(days=day), "itemName": name, "quantity": Decimal(quantity)}
         for day in range(14) for name, quantity in ((("bread", " BREAD ", "Bread")[day % 3], "3" if day < 7 else "2"),)],
        AS_OF, START),
    "new item next to a falling one": lambda: _history(14, {"Juice": ("0", "4"), "Coffee": ("5", "2")}),
    "six items at the word budget": lambda: _history(14, {name: ("2", "3") for name in
                                                          ("Bread", "Milk", "Eggs", "Rice", "Beans", "Sugar")}),
}
DEFAULT_TRIALS = len(SCENARIOS)  # NFR-753: one request per benchmark history.


def displayed_wording_is_grounded(analysis: AnalysisResponse, response: GuidanceResponse) -> bool:
    """Independent re-check of displayed AI wording: grounding again, and every figure exact."""
    eligible = select_for_guidance([e for e in analysis.estimates if e.suggestedQty is not None])
    by_name = {estimate.itemName: estimate for estimate in eligible}
    for item in response.items:
        estimate = by_name.get(item.itemName)
        if estimate is None or (item.suggestedQty, item.trend, item.currentAverage) != (
                estimate.suggestedQty, estimate.trend, estimate.currentAverage):
            return False
    if [item.itemName for item in response.items] != [estimate.itemName for estimate in eligible]:
        return False
    raw = json.dumps({"items": [{"itemName": item.itemName, "suggestedQty": format(item.suggestedQty, "f"),
                                 "message": item.message} for item in response.items]})
    return check_grounding(raw, guidance_evidence(eligible)).passed


def run(provider, trials: int = DEFAULT_TRIALS) -> dict:
    provider = _RecordingProvider(provider)
    names = list(SCENARIOS)
    displayable = ungrounded_displayed = 0
    rules, per_scenario, displayed = Counter(), {name: Counter() for name in names}, []
    for trial in range(trials):
        name = names[trial % len(names)]
        analysis = SCENARIOS[name]()
        response = GuidanceEngine(provider).generate(analysis)
        if response.source == "AI_WORDED":
            displayable += 1
            per_scenario[name]["displayable"] += 1
            if not displayed_wording_is_grounded(analysis, response):
                ungrounded_displayed += 1
            displayed.extend({"scenario": name, "message": item.message} for item in response.items)
        else:
            rules[response.failedRule] += 1
            per_scenario[name][response.failedRule] += 1
    rate = displayable / trials if trials else 0.0
    return {
        "provider": provider.name,
        "trials": trials,
        "displayable": displayable,
        "displayableRate": round(rate, 3),
        "ungroundedDisplayed": ungrounded_displayed,
        "fallbackRules": dict(rules),
        # Why provider calls failed, e.g. "ProviderInvalidOutput: guidance output truncated" when the
        # reply hit max_tokens (1024, M3 9.2); the engine reports all of these as PROVIDER_FAILURE.
        "providerFailures": dict(provider.failures),
        "perScenario": {name: dict(counts) for name, counts in per_scenario.items()},
        "targets": {"displayableRate": DISPLAYABLE_TARGET, "ungroundedDisplayed": 0},
        "passed": trials > 0 and rate >= DISPLAYABLE_TARGET and ungrounded_displayed == 0,
        "displayedMessages": displayed,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--provider", choices=("claude", "mock"), default="claude")
    parser.add_argument("--trials", type=int, default=DEFAULT_TRIALS)
    args = parser.parse_args(argv)
    if args.trials < 1:
        sys.exit("--trials must be at least 1.")
    if args.provider == "claude":
        if not os.getenv("AI_API_KEY"):
            sys.exit("AI_API_KEY is not set: a real-provider benchmark needs an authorized key. No call was made.")
        provider = ClaudeLLMService(os.environ["AI_API_KEY"], os.getenv("AI_GUIDANCE_MODEL") or DEFAULT_GUIDANCE_MODEL)
    else:
        provider = MockLLMService()
    report = run(provider, args.trials)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
