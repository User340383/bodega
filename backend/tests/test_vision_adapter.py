"""ClaudeVisionModel without the network: request shape, error mapping and response handling.

A fake client replaces the Anthropic SDK client, so no API call is made and no key is needed.
These are the paths a real provider failure would take in production (FR-201, FR-205, FR-211).
"""
import base64
import json
from types import SimpleNamespace

import anthropic
import httpx
import pytest

from app import vision
from app.vision import (ClaudeVisionModel, MockVisionModel, ProviderFatalError, ProviderRetryableError,
                        ProviderTimeoutError, UnavailableVisionModel)

GOOD_INPUT = {"overallConfidence": 0.9, "lines": [{
    "itemName": "Bread", "quantity": 3, "unitPrice": 1.5,
    "itemNameConfidence": 0.95, "quantityConfidence": 0.9, "unitPriceConfidence": 0.88}]}
REQUEST = httpx.Request("POST", "https://api.anthropic.com/v1/messages")


def response(*blocks, stop_reason="tool_use"):
    return SimpleNamespace(stop_reason=stop_reason, content=list(blocks))


def tool_block(payload, name="record_sales"):
    return SimpleNamespace(type="tool_use", name=name, input=payload)


class FakeMessages:
    def __init__(self, result):
        self.result = result
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def model_returning(result):
    model = ClaudeVisionModel("test-key-not-real", "claude-sonnet-5-5")
    fake = FakeMessages(result)
    model.client = SimpleNamespace(beta=SimpleNamespace(messages=fake))
    return model, fake


def status_error(cls, code):
    return cls(f"HTTP {code}", response=httpx.Response(code, request=REQUEST), body=None)


def test_text_request_shape_follows_the_current_api():
    model, fake = model_returning(response(tool_block(GOOD_INPUT)))
    result = model.extract_from_text("Bread 3 1.50", "prompt", 30)
    assert result.lines[0].itemName == "Bread"
    sent = fake.kwargs
    assert sent["model"] == "claude-sonnet-5-5" and sent["timeout"] == 30 and sent["system"] == "prompt"
    # Current Claude models reject forced tool choice and non-default temperature (HTTP 400).
    assert sent["tool_choice"] == {"type": "auto"} and "temperature" not in sent
    assert sent["tools"][0]["name"] == "record_sales" and sent["tools"][0]["strict"] is True
    assert sent["betas"] == ["server-side-fallback-2026-07-01"]
    assert sent["extra_body"] == {"fallbacks": "default"}
    assert sent["messages"] == [{"role": "user", "content": [{"type": "text", "text": "Bread 3 1.50"}]}]


def test_image_is_sent_as_base64_jpeg():
    model, fake = model_returning(response(tool_block(GOOD_INPUT)))
    model.extract_from_image(b"\xff\xd8jpeg-bytes", "prompt", 30)
    block = fake.kwargs["messages"][0]["content"][0]
    assert block["type"] == "image" and block["source"]["media_type"] == "image/jpeg"
    assert base64.b64decode(block["source"]["data"]) == b"\xff\xd8jpeg-bytes"


def test_tool_input_given_as_a_json_string_is_parsed():
    model, _ = model_returning(response(tool_block(json.dumps(GOOD_INPUT))))
    assert model.extract_from_text("x", "p", 30).overallConfidence == 0.9


def test_text_before_the_tool_call_is_skipped():
    text = SimpleNamespace(type="text", name=None, input=None)
    model, _ = model_returning(response(text, tool_block(GOOD_INPUT)))
    assert len(model.extract_from_text("x", "p", 30).lines) == 1


def test_refusal_is_fatal_and_not_retried():
    model, _ = model_returning(response(stop_reason="refusal"))
    with pytest.raises(ProviderFatalError, match="refusal"):
        model.extract_from_text("x", "p", 30)


@pytest.mark.parametrize("blocks", [
    [SimpleNamespace(type="text", name=None, input=None)],   # answered in prose
    [tool_block(GOOD_INPUT, name="other_tool")],              # wrong tool
    [],                                                        # empty reply
])
def test_reply_without_record_sales_is_retryable(blocks):
    model, _ = model_returning(response(*blocks, stop_reason="end_turn"))
    with pytest.raises(ProviderRetryableError, match="no record_sales call"):
        model.extract_from_text("x", "p", 30)


def test_schema_invalid_tool_input_is_retryable():
    bad = {**GOOD_INPUT, "overallConfidence": 7}
    model, _ = model_returning(response(tool_block(bad)))
    with pytest.raises(ProviderRetryableError, match="schema-invalid"):
        model.extract_from_text("x", "p", 30)


@pytest.mark.parametrize("error, expected", [
    (anthropic.APITimeoutError(request=REQUEST), ProviderTimeoutError),
    (anthropic.APIConnectionError(request=REQUEST), ProviderRetryableError),
    (status_error(anthropic.RateLimitError, 429), ProviderRetryableError),
    (status_error(anthropic.InternalServerError, 503), ProviderRetryableError),
    (status_error(anthropic.BadRequestError, 400), ProviderFatalError),
    (status_error(anthropic.AuthenticationError, 401), ProviderFatalError),
])
def test_sdk_errors_map_to_retryable_or_fatal(error, expected):
    model, _ = model_returning(error)
    with pytest.raises(expected):
        model.extract_from_text("x", "p", 30)


def test_client_has_sdk_retries_off():
    assert ClaudeVisionModel("test-key-not-real").client.max_retries == 0


@pytest.mark.parametrize("provider, key, expected", [
    ("mock", None, MockVisionModel),
    ("claude", "test-key-not-real", ClaudeVisionModel),
    ("claude", None, UnavailableVisionModel),   # D-38: no key, no call
    ("", "test-key-not-real", UnavailableVisionModel),
    ("other", "test-key-not-real", UnavailableVisionModel),
])
def test_provider_selection(monkeypatch, provider, key, expected):
    monkeypatch.setenv("AI_PROVIDER", provider)
    if key:
        monkeypatch.setenv("AI_API_KEY", key)
    else:
        monkeypatch.delenv("AI_API_KEY", raising=False)
    monkeypatch.delenv("AI_EXTRACTION_MODEL", raising=False)
    model = vision.get_vision_model()
    assert type(model) is expected
    if expected is ClaudeVisionModel:
        assert model.model_name == "claude-sonnet-5-5"
