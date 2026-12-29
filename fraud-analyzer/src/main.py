from fastapi import Depends, FastAPI

from src import services
from src.components.settings import Settings
from src.dependencies import get_settings
from src.wire import AnalysisRequest, AnalysisResponse

app = FastAPI()


@app.get("/")
def read_root():
    return {"service": "fraud-analizer"}


@app.get("/version")
def version():
    return {"service": "fraud-analizer", "version": "0.0.1"}


@app.post("/analyses", response_model=AnalysisResponse)
def analyze(
    request: AnalysisRequest,
    settings: Settings = Depends(get_settings),
):
    return services.analyze(request, settings.amount_limit)
