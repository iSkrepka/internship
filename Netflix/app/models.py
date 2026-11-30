from sqlalchemy import Column, Integer, String, Text
from app.database import Base


class NetflixShow(Base):
    __tablename__ = "netflix_shows"

    show_id = Column(String(32), primary_key=True, index=True)
    type = Column(String(50), index=True)
    title = Column(String(255), index=True)
    director = Column(Text, nullable=True)
    cast = Column(Text, nullable=True)
    country = Column(String(255), index=True, nullable=True)
    date_added = Column(String(100), nullable=True)
    release_year = Column(Integer, index=True)
    rating = Column(String(32), index=True, nullable=True)
    duration = Column(String(50), nullable=True)
    listed_in = Column(Text, index=True)
    description = Column(Text, nullable=True)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)