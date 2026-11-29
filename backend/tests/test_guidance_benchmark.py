"""The NFR-753 guidance benchmark harness itself, run with deterministic providers.

This proves the harness measures what NFR-753 asks. It is NOT a benchmark result: the real target
needs the real provider and an authorized key (docs/TRACEABILITY.md).
"""
import json

import pytest

import app.guidance as guidance_module
from app.grounding import GroundingResult
from benchmarks.guidance_benchmark import SCENARIOS, main, run
from app.llm import MockLLMService, MockScenario


def test_methodology_is_20_benchmark_histories_with_one_request_each():
    # Milestone 2 NFR-753: "Across 20 benchmark sales histories with eligible items ..."
    from benchmarks.guidance_benchmark import DEFAULT_TRIALS
    assert len(SCENARIOS) == 20 and DEFAULT_TRIALS == 20
    fingerprints = {build().model_dump_json() for build in SCENARIOS.values()}
    assert len(fingerprints) == 20  # Twenty different histories, not repeats.
    report = run(MockLLMService())
    assert report['trials'] == 20 and all(counts == {'displayable': 1} for counts in report['perScenario'].values())


def test_every_scenario_is_eligible_for_guidance():
    for name, build in SCENARIOS.items():
        analysis = build()
        assert any(e.suggestedQty is not None for e in analysis.estimates), name
    trends = {e.trend for build in SCENARIOS.values() for e in build().estimates}
    assert trends == {'UP', 'DOWN', 'STABLE', 'INSUFFICIENT_DATA'}


def test_grounded_provider_meets_the_target():
    provider = MockLLMService()
    report = run(provider, trials=20)
    assert len(provider.calls) == 20
    assert (report['trials'], report['displayable'], report['displayableRate']) == (20, 20, 1.0)
    assert (report['ungroundedDisplayed'], report['fallbackRules'], report['passed']) == (0, {}, True)
    assert len(report['displayedMessages']) >= 20


def test_rejected_wording_counts_against_displayability_but_is_never_displayed():
    report = run(MockLLMService(MockScenario.WRONG_TREND), trials=10)
    assert (report['displayable'], report['displayableRate'], report['passed']) == (0, 0.0, False)
    assert report['fallbackRules'] == {'TREND_MISMATCH': 10}
    assert report['ungroundedDisplayed'] == 0 and report['displayedMessages'] == []


class FailsEveryNth:
    name = 'fails-every-nth'

    def __init__(self, n):
        self.inner, self.calls, self.n = MockLLMService(), 0, n

    def generate(self, request):
        self.calls += 1
        if self.calls % self.n == 0:
            raise RuntimeError('simulated outage')
        return self.inner.generate(request)


@pytest.mark.parametrize('n,trials,displayable,rate,passed', [
    (5, 10, 8, 0.8, True),     # Exactly 80% meets "at least 80%".
    (4, 12, 9, 0.75, False),   # Below the target.
])
def test_displayability_threshold_is_at_least_80_percent(n, trials, displayable, rate, passed):
    report = run(FailsEveryNth(n), trials=trials)
    assert (report['displayable'], report['displayableRate'], report['passed']) == (displayable, rate, passed)
    assert report['fallbackRules'] == {'PROVIDER_FAILURE': trials - displayable}
    assert report['ungroundedDisplayed'] == 0


def test_harness_catches_ungrounded_wording_even_if_the_engine_lets_it_through(monkeypatch):
    # Simulate a defect in the engine's own grounding step: the independent re-check must count it.
    monkeypatch.setattr(guidance_module, 'check_grounding',
                        lambda raw, evidence: GroundingResult(True, messages={
                            entry['itemName'].strip().casefold(): entry['message']
                            for entry in json.loads(raw)['items']}))
    report = run(MockLLMService(MockScenario.UNSUPPORTED_NUMBER), trials=10)
    assert report['displayable'] == 10
    assert report['ungroundedDisplayed'] == 10 and report['passed'] is False


def test_provider_failures_are_told_apart_without_recording_provider_text():
    from app.llm import ProviderInvalidOutput, ProviderRefused

    class Failing:
        name = 'failing'

        def __init__(self):
            self.calls = 0

        def generate(self, request):
            self.calls += 1
            if self.calls % 3 == 1:
                raise ProviderInvalidOutput('guidance output truncated')  # max_tokens reached
            if self.calls % 3 == 2:
                raise ProviderRefused
            raise RuntimeError('SECRET provider detail')

    report = run(Failing(), trials=6)
    assert report['fallbackRules'] == {'PROVIDER_FAILURE': 6}
    assert report['providerFailures'] == {'ProviderInvalidOutput: guidance output truncated': 2,
                                          'ProviderRefused': 2, 'RuntimeError': 2}
    assert 'SECRET' not in json.dumps(report)


def test_real_provider_needs_a_key_and_makes_no_call_without_one(monkeypatch):
    monkeypatch.delenv('AI_API_KEY', raising=False)
    with pytest.raises(SystemExit) as stopped:
        main(['--provider', 'claude'])
    assert 'No call was made' in str(stopped.value)
    with pytest.raises(SystemExit):
        main(['--provider', 'mock', '--trials', '0'])


def test_mock_cli_prints_a_passing_report(capsys):
    assert main(['--provider', 'mock', '--trials', '10']) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['passed'] and report['provider'] == 'mock' and report['trials'] == 10
