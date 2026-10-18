from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase

from flask_limiter import Limiter
from flask_limiter.util import get_remote_address


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(
    model_class=Base
)