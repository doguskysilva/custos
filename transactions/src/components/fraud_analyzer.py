import httpx

from src.wire import FraudAnalysisRequest, FraudAnalysisResponse


class FraudAnalysisError(Exception):
    """The fraud analyzer gave no usable answer."""


class FraudAnalyzerClient:
    def __init__(
        self,
        base_url: str,
        timeout: float,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._http = httpx.Client(
            base_url=base_url, timeout=timeout, transport=transport
        )

    def analyze(self, request: FraudAnalysisRequest) -> FraudAnalysisResponse:
        try:
            response = self._http.post(
                "/analyses", json=request.model_dump(mode="json")
            )
            response.raise_for_status()
            answer = FraudAnalysisResponse.model_validate(response.json())
        except (httpx.HTTPError, ValueError) as exc:
            raise FraudAnalysisError(str(exc)) from exc

        if answer.transaction_id != request.transaction_id:
            raise FraudAnalysisError(
                f"answer is for transaction {answer.transaction_id}, "
                f"expected {request.transaction_id}"
            )
        return answer

    def close(self) -> None:
        self._http.close()
