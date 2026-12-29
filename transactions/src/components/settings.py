from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "transactions"
    database_url: str = "sqlite:///resources/transactions.db"
    fraud_analyzer_url: str = "http://localhost:8082"
    fraud_analyzer_timeout: float = 2.0
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"
    # Seconds a publish may wait for RabbitMQ before it is given up.
    publish_timeout: float = 2.0
