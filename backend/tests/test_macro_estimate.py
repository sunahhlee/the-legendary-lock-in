import json
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.auth import get_current_user_id
from app.config import settings
from app.main import app

URL = "/api/macros/estimate"


@pytest.fixture
def client(monkeypatch):
    app.dependency_overrides[get_current_user_id] = lambda: "00000000-0000-0000-0000-000000000001"
    monkeypatch.setattr(settings, "TOGETHER_API_KEY", "test-key")
    yield TestClient(app)
    app.dependency_overrides.clear()


def _provider(content):
    body = {"choices": [{"message": {"content": content}}]}
    return httpx.Response(200, json=body, request=httpx.Request("POST", "http://x"))


def test_complete_response(client):
    # Shape the live model actually returns: no "type" tag (see discriminator bug).
    content = json.dumps({"result": {"calories": 95, "protein_grams": 0}})
    with patch("app.llm.macro_estimate.httpx.post", return_value=_provider(content)) as post:
        res = client.post(URL, json={"query": "one apple"})
    assert res.status_code == 200
    assert res.json() == {"type": "complete", "calories": 95, "protein_grams": 0}
    sent = post.call_args.kwargs["json"]
    assert sent["messages"][1]["content"] == "one apple"
    assert sent["temperature"] == 0
    assert sent["reasoning_effort"] == 50
    assert sent["model"] == "deepseek-ai/DeepSeek-V4.1-Flash-1017"


def test_handoff_response(client):
    content = json.dumps({"result": {"reason": "Not about food"}})
    with patch("app.llm.macro_estimate.httpx.post", return_value=_provider(content)):
        res = client.post(URL, json={"query": "write me a poem"})
    assert res.status_code == 200
    assert res.json() == {"type": "handoff", "reason": "Not about food"}


def test_provider_exception_503(client):
    with patch("app.llm.macro_estimate.httpx.post", side_effect=httpx.ConnectTimeout("secret detail")):
        res = client.post(URL, json={"query": "apple"})
    assert res.status_code == 503
    assert res.json() == {"detail": "llm_unavailable"}


def test_provider_5xx_503(client):
    resp = httpx.Response(500, text="boom", request=httpx.Request("POST", "http://x"))
    with patch("app.llm.macro_estimate.httpx.post", return_value=resp):
        res = client.post(URL, json={"query": "apple"})
    assert res.status_code == 503
    assert res.json() == {"detail": "llm_unavailable"}


@pytest.mark.parametrize("content", ["not json", json.dumps({"result": {"type": "complete", "calories": "x"}}), json.dumps({"foo": 1})])
def test_unparseable_output_503(client, content):
    with patch("app.llm.macro_estimate.httpx.post", return_value=_provider(content)):
        res = client.post(URL, json={"query": "apple"})
    assert res.status_code == 503
    assert res.json() == {"detail": "llm_unavailable"}


def test_missing_key_503_without_calling_provider(client, monkeypatch):
    monkeypatch.setattr(settings, "TOGETHER_API_KEY", None)
    with patch("app.llm.macro_estimate.httpx.post") as post:
        res = client.post(URL, json={"query": "apple"})
    assert res.status_code == 503
    assert res.json() == {"detail": "llm_unavailable"}
    post.assert_not_called()


@pytest.mark.parametrize("q", ["", "   \n"])
def test_blank_query_422(client, q):
    with patch("app.llm.macro_estimate.httpx.post") as post:
        res = client.post(URL, json={"query": q})
    assert res.status_code == 422
    post.assert_not_called()
