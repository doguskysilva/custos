"""Fake fraud-analyzer transports, so tests never open a network connection."""

import httpx

from src.components.fraud_analyzer import FraudAnalyzerClient


def unreachable(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError(
        "fraud-analyzer is not available in tests", request=request
    )


def fraud_client_for(handler) -> FraudAnalyzerClient:
    return FraudAnalyzerClient(
        "http://fraud-analyzer.test", 2.0, transport=httpx.MockTransport(handler)
    )
