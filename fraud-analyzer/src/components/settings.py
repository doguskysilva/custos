from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "fraud-analizer"
    # Transactions above this amount are discarded. Set with AMOUNT_LIMIT.
    amount_limit: int = 10000
