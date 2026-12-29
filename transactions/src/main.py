from contextlib import asynccontextmanager
from logging import Logger

from fastapi import Depends, FastAPI, status
from sqlmodel import Session

from src import dependencies, services, wire
from src.components.database import init_database
from src.components.fraud_analyzer import FraudAnalyzerClient


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_database(dependencies.get_settings())
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/")
def read_root():
    return {"service": "transactions"}


@app.get("/version")
def version():
    return {"service": "transactions", "version": "0.0.1"}


@app.post(
    "/transactions",
    status_code=status.HTTP_201_CREATED,
    response_model=wire.TransactionOut,
)
async def create_transaction(
    transaction: wire.TransactionIn,
    db: Session = Depends(dependencies.get_database),
    logger: Logger = Depends(dependencies.get_logger),
    fraud_client: FraudAnalyzerClient = Depends(dependencies.get_fraud_client),
):
    return services.create_transaction(transaction, db, logger, fraud_client)
