from src.wire import AnalysisRequest, AnalysisResponse


def analyze(request: AnalysisRequest, amount_limit: int) -> AnalysisResponse:
    """Pure rule: discard amounts above the limit, approve the rest."""
    status = "discarded" if request.amount > amount_limit else "approved"
    return AnalysisResponse(transaction_id=request.transaction_id, status=status)
