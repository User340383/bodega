"""Exact analysis math without a database: BaselineAnalyzer with injected records."""
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction

import pytest

from app.analysis import BaselineAnalyzer, build_analysis, classify_trend, decimal_text
from conftest import _t, AS_OF, logged_dates

START = date(2026, 4, 3)


def rows(dates, quantity, item='Bread'):
    return [{'saleDate': day, 'itemName': item, 'quantity': Decimal(str(quantity))} for day in dates]


def only(result):
    assert len(result.estimates) == 1
    return result.estimates[0]


def test_required_worked_example():
    dates = logged_dates(14)
    records = rows(dates[:7], 2) + rows(dates[7:], 4)
    estimate = only(build_analysis(records, AS_OF, START))
    assert _t(estimate.previousAverage) == '2'
    assert _t(estimate.currentAverage) == '4'
    assert estimate.trend == 'UP'
    assert _t(estimate.suggestedQty) == '28'
    assert _t(estimate.changePercent) == '100'


@pytest.mark.parametrize('value,accepted', [
    (date(2026, 4, 30), True),      # A Python caller passing a real date.
    ('2026-04-30', True),
    ('20260430', False), ('2026-4-30', False), ('2026-04-30T00:00:00', False),
    (1777507200, False), (None, False),
])
def test_iso_date_accepts_only_dates_and_yyyy_mm_dd_text(value, accepted):
    from pydantic import TypeAdapter, ValidationError
    from app.analysis import IsoDate
    adapter = TypeAdapter(IsoDate)
    if accepted:
        assert adapter.validate_python(value) == date(2026, 4, 30)
    else:
        with pytest.raises(ValidationError):
            adapter.validate_python(value)


def reference_analysis(records):
    """The M3 5.5 rules written plainly (no pandas, no shortcuts), as an independent oracle."""
    import math
    from collections import defaultdict
    daily = defaultdict(Fraction)
    for row in records:
        daily[(row['saleDate'], row['itemName'].strip().casefold())] += Fraction(row['quantity'])
    dates = sorted({day for day, _ in daily})
    result = {}
    def window_total(key, window):
        return sum((daily.get((day, key), Fraction(0)) for day in window), Fraction(0))

    for key in sorted({item for _, item in daily}):
        entry = {'current': None, 'previous': None, 'suggested': None, 'trend': 'INSUFFICIENT_DATA'}
        if len(dates) >= 7:
            current = window_total(key, dates[-7:]) / 7
            entry.update(current=current, suggested=math.ceil(current * 7))
            if len(dates) >= 14:
                previous = window_total(key, dates[-14:-7]) / 7
                change = None if previous == 0 else (current - previous) / previous
                trend = ('UP' if current > 0 else 'STABLE') if change is None else (
                    'UP' if change > Fraction(1, 10) else 'DOWN' if change < Fraction(-1, 10) else 'STABLE')
                entry.update(previous=previous, trend=trend)
        result[key] = entry
    return result


def test_build_analysis_matches_an_independent_reference_on_random_histories():
    # Guards the NFR-703 optimisation (columnar reads, cached text): any change in a figure fails here.
    import random
    rng = random.Random(753)
    labels = ['Bread', ' bread ', 'BREAD', 'Milk', 'Eggs', 'Café', 'Coke 2L']
    quantities = ['1', '2.5', '0.01', '99999.99', '3.33', '7', '10.10', '0.25']
    histories = []
    for _ in range(200):
        days = sorted(rng.sample(range(28), rng.randint(0, 28)))
        histories.append([{'saleDate': START + timedelta(days=d), 'itemName': rng.choice(labels),
                           'quantity': Decimal(rng.choice(quantities))}
                          for d in days for _ in range(rng.randint(1, 5))])
    # Random data rarely lands on a threshold, so the boundaries are added explicitly.
    dates = logged_dates(14)
    for earlier, recent in [('10', '11'), ('10', '9'), ('10', '11.01'), ('10', '8.99'), ('0', '1'), ('0', '0.01'), ('3', '0.01')]:
        histories.append([{'saleDate': day, 'itemName': 'Bread', 'quantity': Decimal(recent if i >= 7 else earlier)}
                          for i, day in enumerate(dates) if Decimal(recent if i >= 7 else earlier) > 0]
                         + [{'saleDate': day, 'itemName': 'Milk', 'quantity': Decimal('1')} for day in dates])
    for records in histories:
        expected = reference_analysis(records)
        actual = {e.itemKey: e for e in build_analysis(records, AS_OF, START).estimates}
        assert set(actual) == set(expected)
        for key, want in expected.items():
            got = actual[key]
            assert got.trend == want['trend']
            assert (None if got.suggestedQty is None else int(got.suggestedQty)) == want['suggested']
            if want['current'] is None:
                assert got.currentAverage is None
            else:
                assert Fraction(Decimal(got.currentTotal)) == want['current'] * 7  # Totals are exact.
                if not got.currentAverageRounded:
                    assert Fraction(Decimal(got.currentAverage)) == want['current']
            if want['previous'] is not None:
                assert Fraction(Decimal(got.previousTotal)) == want['previous'] * 7


def test_analyzer_requests_the_inclusive_28_day_bounds():
    requested = []
    result = BaselineAnalyzer(lambda start, end: requested.append((start, end)) or []).analyze(AS_OF)
    assert requested == [(START, AS_OF)]
    assert (result.historyStart, result.historyEnd) == (START, AS_OF)


@pytest.mark.parametrize('current,previous,expected', [
    ('11', '10', 'STABLE'),  # Exactly +10%.
    ('9', '10', 'STABLE'),  # Exactly -10%.
    ('10', '10', 'STABLE'),
    ('11.000000000000000000000000000001', '10', 'UP'),
    ('8.999999999999999999999999999999', '10', 'DOWN'),
    ('1.1', '1', 'STABLE'),
    ('0.9', '1', 'STABLE'),
    ('1', '0', 'UP'),
    ('0', '0', 'STABLE'),
    ('0', '1', 'DOWN'),
])
def test_trend_thresholds_are_exact(current, previous, expected):
    assert classify_trend(Fraction(Decimal(current)), Fraction(Decimal(previous))) == expected


def test_zero_prior_average_reports_up_without_a_percentage():
    dates = logged_dates(14)
    records = rows(dates[:7], 1, 'Milk') + rows(dates[7:], 3, 'Bread')
    bread = {e.itemKey: e for e in build_analysis(records, AS_OF, START).estimates}['bread']
    assert (_t(bread.previousAverage), bread.trend, _t(bread.changePercent)) == ('0', 'UP', None)


@pytest.mark.parametrize('total,expected', [('10', '10'), ('10.0000001', '11'), ('0.1', '1'), ('21', '21')])
def test_planning_quantity_is_the_exact_ceiling(total, expected):
    # 10/7*7 is 10.000000000000002 in floats, which would wrongly round up to 11.
    dates = logged_dates(7)
    records = rows(dates[:1], total)
    records += [{'saleDate': day, 'itemName': 'Other', 'quantity': Decimal('1')} for day in dates]
    bread = {e.itemKey: e for e in build_analysis(records, AS_OF, START).estimates}['bread']
    assert _t(bread.suggestedQty) == expected


def test_repeating_average_is_flagged_rounded_while_total_stays_exact():
    dates = logged_dates(7)
    estimate = only(build_analysis(rows(dates[:1], 10) + rows(dates[1:], 1), AS_OF, START))
    assert _t(estimate.currentTotal) == '16'
    assert _t(estimate.currentAverage) == '2.285714'
    assert estimate.currentAverageRounded is True
    assert _t(estimate.suggestedQty) == '16'


def test_precision_survives_values_float_and_default_decimal_cannot_hold():
    dates = logged_dates(7)
    large = Decimal('123456789012345678901.1234567')
    records = [{'saleDate': day, 'itemName': 'Bread', 'quantity': large} for day in dates]
    records += [{'saleDate': dates[0], 'itemName': 'Bread', 'quantity': Decimal('0.0000000000000000000000000000001')}]
    estimate = only(build_analysis(records, AS_OF, START))
    # Default Decimal context (28 digits) and float would both lose these trailing digits.
    assert Fraction(Decimal(_t(estimate.currentTotal))) == 7 * Fraction(large) + Fraction(1, 10**31)


def test_float_artifacts_do_not_appear():
    dates = logged_dates(7)
    records = rows(dates[:1], '0.1') + rows(dates[:1], '0.2') + rows(dates[1:], 1)
    estimate = only(build_analysis(records, AS_OF, START))
    assert _t(estimate.series[0].quantity) == '0.3'
    assert _t(estimate.currentTotal) == '6.3'
    assert _t(estimate.currentAverage) == '0.9'
    assert estimate.currentAverageRounded is False


@pytest.mark.parametrize('quantity,expected_qty', [
    ('1e-400', 1),  # A tiny positive total still rounds up to one.
    ('1' + '0' * 5000, 7 * 10**5000),  # Longer than Python's 4,300-digit int-to-str limit.
], ids=['tiny', 'huge'])
def test_extreme_numeric_values_do_not_fail(quantity, expected_qty):
    estimate = only(build_analysis(rows(logged_dates(7), quantity), AS_OF, START))
    assert Fraction(Decimal(_t(estimate.currentAverage))) == Fraction(Decimal(quantity))
    assert Fraction(Decimal(_t(estimate.suggestedQty))) == expected_qty


def test_decimal_text_keeps_significant_digits_for_tiny_repeating_values():
    text, rounded = decimal_text(Fraction(1, 7) * Fraction(1, 10**20))
    assert rounded and text.startswith('0.' + '0' * 20 + '142857')
    assert decimal_text(Fraction(-5, 2)) == ('-2.5', False)
    assert decimal_text(Fraction(0)) == ('0', False)
    assert decimal_text(Fraction(100)) == ('100', False)


def test_labels_normalize_case_and_whitespace_without_merging_synonyms():
    dates = logged_dates(7)
    records = [{'saleDate': day, 'itemName': name, 'quantity': Decimal('1')}
               for day, name in zip(dates, ['bread', ' BREAD ', 'Bread', 'bread\t', 'BREAD', 'bread', 'Bread '], strict=True)]
    records.append({'saleDate': dates[0], 'itemName': 'Loaf', 'quantity': Decimal('1')})
    estimates = {e.itemKey: e for e in build_analysis(records, AS_OF, START).estimates}
    assert set(estimates) == {'bread', 'loaf'}
    assert estimates['bread'].itemName == 'Bread'  # Most recent spelling, trimmed.
    assert _t(estimates['bread'].currentTotal) == '7'
