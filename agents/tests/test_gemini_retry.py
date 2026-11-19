import asyncio

import pytest
from google.genai import errors
from strands.models.gemini import GeminiModel
from strands.types.exceptions import ModelThrottledException

import models


def test_gemini_503_becomes_a_throttle_so_strands_retries_it(monkeypatch):
    async def high_demand(self, *args, **kwargs):
        raise errors.ServerError(503, {"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}})
        yield  # an async generator, like the real stream

    monkeypatch.setattr(GeminiModel, "stream", high_demand)
    model = models._retrying_gemini_class()(client_args={"api_key": "x"}, model_id="gemini-test")

    async def consume():
        async for _ in model.stream([]):
            pass

    with pytest.raises(ModelThrottledException):
        asyncio.run(consume())
