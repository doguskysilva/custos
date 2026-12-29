from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "notifications"
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"
    # How many recent event ids are remembered to skip duplicates.
    seen_events_limit: int = 10000
