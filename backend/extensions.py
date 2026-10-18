from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase

from flask_limiter import Limiter
from flask_limiter.util import get_remote_address


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(
    model_class=Base
)


# Shared counters are backed by Redis in the Docker deployment. The in-memory
# backend is only suitable for local development with a single app process.
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["1200 per minute", "60000 per hour"],
    strategy="sliding-window-counter",
    storage_options={"socket_connect_timeout": 1, "socket_timeout": 1}
)
