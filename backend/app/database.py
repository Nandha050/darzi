import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import dotenv_values
from sqlalchemy import JSON, Column, ForeignKey, Integer, String, create_engine, event
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
for key, value in dotenv_values(ENV_FILE).items():
    if key in {"DATABASE_URL", "APP_TIMEZONE", "FRONTEND_ORIGIN"} and value:
        os.environ.setdefault(key, value)


def voice_setting(name):
    return os.environ.get(name, dotenv_values(ENV_FILE).get(name))


zone = ZoneInfo(os.getenv("APP_TIMEZONE", "Asia/Kolkata"))


def now():
    return datetime.now(zone).isoformat(timespec="seconds")


engine = create_engine(
    os.getenv("DATABASE_URL", "sqlite:///./darzi.db"),
    connect_args={"check_same_thread": False},
)


@event.listens_for(engine, "connect")
def keys(conn, _):
    conn.execute("PRAGMA foreign_keys=ON")


Session = sessionmaker(engine)
Base = declarative_base()


class Row:
    id = Column(Integer, primary_key=True)
    created = Column(String, default=now)


class Customer(Row, Base):
    __tablename__ = "customers"
    name = Column(String)
    phone = Column(String)
    address = Column(String)
    language = Column(String)
    aliases = relationship("Alias", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="customer")


class Alias(Row, Base):
    __tablename__ = "aliases"
    customer_id = Column(ForeignKey("customers.id"))
    name = Column(String)
    normalized = Column(String, index=True)


class Order(Row, Base):
    __tablename__ = "orders"
    customer_id = Column(ForeignKey("customers.id"))
    customer = relationship(Customer, back_populates="orders")
    delivery = Column(String)
    total = Column(Integer)
    status = Column(String)
    notes = Column(String)
    language = Column(String)
    version = Column(Integer, default=1)
    source = relationship("OrderTranscript", uselist=False, cascade="all, delete-orphan")
    garments = relationship("Garment", cascade="all, delete-orphan")
    payments = relationship("Payment", order_by="Payment.id")


class OrderTranscript(Base):
    __tablename__ = "order_transcripts"
    order_id = Column(ForeignKey("orders.id"), primary_key=True)
    transcript = Column(String, nullable=False)


class Garment(Row, Base):
    __tablename__ = "garments"
    order_id = Column(ForeignKey("orders.id"))
    kind = Column(String)
    original = Column(String)
    quantity = Column(Integer)
    instructions = Column(String)
    unit = Column(String)
    measurements = relationship("Measurement", cascade="all, delete-orphan")


class Measurement(Row, Base):
    __tablename__ = "measurements"
    garment_id = Column(ForeignKey("garments.id"))
    name = Column(String)
    value = Column(String)


class Payment(Row, Base):
    __tablename__ = "payments"
    order_id = Column(ForeignKey("orders.id"))
    amount = Column(Integer)
    kind = Column(String)
    token = Column(String, unique=True)


class Conversation(Row, Base):
    __tablename__ = "sessions"
    language = Column(String)
    ended = Column(String)


class Audit(Row, Base):
    __tablename__ = "audit"
    session_id = Column(ForeignKey("sessions.id"))
    token = Column(String, unique=True)
    action = Column(String)
    before = Column(JSON)
    after = Column(JSON)


Base.metadata.create_all(engine)
