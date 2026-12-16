import secrets
import unicodedata
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from rapidfuzz.fuzz import ratio
from sqlalchemy import text

from .database import (
    Alias,
    Audit,
    Customer,
    Garment,
    Measurement,
    Order,
    OrderTranscript,
    Payment,
    Session,
    now,
)


def norm(s):
    return " ".join(unicodedata.normalize("NFKC", s).casefold().split())


def today():
    return date.fromisoformat(now()[:10])


def money(paise):
    return str(Decimal(paise) / 100)


def cents(value):
    return int(Decimal(str(value)) * 100)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Item(Input):
    kind: Literal["shirt", "pant", "blouse", "kurta", "salwar", "other"]
    original: str = ""
    quantity: int = Field(default=1, ge=1, le=999)
    instructions: str = ""
    unit: Literal["in", "cm", ""] = ""
    measurements: dict[str, Decimal] = {}

    @model_validator(mode="after")
    def check(self):
        if self.measurements and not self.unit:
            raise ValueError("Confirm inches or cm")
        if any(
            not k.strip() or not 0 < v <= 1000 for k, v in self.measurements.items()
        ):
            raise ValueError("Invalid measurement")
        return self


class Change(Input):
    action: Literal["create", "edit", "payment", "customer"]
    customer_id: int | None = Field(None, gt=0)
    order_id: int | None = Field(None, gt=0)
    name: str = ""
    phone: str = Field("", pattern=r"^([0-9]{10})?$")
    address: str = ""
    aliases: list[str] = []
    language: Literal["en", "hi", "te"] = "en"
    delivery: date | None = None
    total: Decimal | None = Field(None, ge=0, max_digits=11, decimal_places=2)
    amount: Decimal = Field(Decimal(0), ge=0, max_digits=11, decimal_places=2)
    status: Literal["pending", "in_progress", "ready", "delivered", "cancelled"] = (
        "pending"
    )
    notes: str = ""
    transcript: str = ""
    garments: list[Item] = []


def profile(c):
    return dict(
        customer_id=c.id,
        name=c.name,
        phone=c.phone,
        address=c.address,
        aliases=[a.name for a in c.aliases],
        language=c.language,
    )


def record(o):
    paid = sum(p.amount for p in o.payments)
    active = o.status not in ("delivered", "cancelled")
    return dict(
        **profile(o.customer),
        order_id=o.id,
        created=o.created,
        delivery=o.delivery,
        total=money(o.total),
        paid=money(paid),
        balance=money(o.total - paid),
        status=o.status,
        active=active,
        overdue=active and o.delivery < today().isoformat(),
        notes=o.notes,
        transcript=o.source.transcript if o.source else "",
        order_language=o.language,
        version=o.version,
        garments=[
            dict(
                kind=g.kind,
                original=g.original,
                quantity=g.quantity,
                instructions=g.instructions,
                unit=g.unit,
                measurements={m.name: m.value for m in g.measurements},
            )
            for g in o.garments
        ],
        payments=[
            dict(amount=money(p.amount), kind=p.kind, date=p.created)
            for p in o.payments
        ],
    )


def lookup(db, q=""):
    key = norm(q)
    results = []
    for c in db.query(Customer):
        names = [norm(c.name)] + [a.normalized for a in c.aliases]
        exact = key in names or key == c.phone
        if (
            not key
            or exact
            or key in c.phone
            or any(key in n or ratio(key, n) >= 73 for n in names)
        ):
            results.append(dict(**profile(c), exact=bool(key and exact)))
    return sorted(results, key=lambda x: not x["exact"])


def report(db, customer_id=None, order_id=None, period="all"):
    query = db.query(Order)
    if customer_id:
        query = query.filter_by(customer_id=customer_id)
    if order_id:
        query = query.filter_by(id=order_id)
    rows = [record(o) for o in query.order_by(Order.id.desc())]
    d = today()
    day = str(d)
    filters = {
        "all": lambda r: True,
        "pending": lambda r: r["active"],
        "overdue": lambda r: r["overdue"],
        "today": lambda r: r["active"] and r["delivery"] == day,
        "tomorrow": lambda r: (
            r["active"] and r["delivery"] == str(d + timedelta(days=1))
        ),
        "week": lambda r: (
            r["active"]
            and day <= r["delivery"] <= str(d + timedelta(days=6 - d.weekday()))
        ),
        "completed_today": lambda r: (
            r["order_id"] in completed and r["status"] == "delivered"
        ),
    }
    if period not in filters:
        raise ValueError("Invalid period")
    if period == "completed_today":
        completed = {
            a.after["order_id"]
            for a in db.query(Audit).filter(Audit.created.startswith(day))
            if a.after.get("status") == "delivered"
            and (a.before or {}).get("status") != "delivered"
        }
    rows = list(filter(filters[period], rows))
    counts = Counter()
    for r in rows:
        if r["active"] and r["status"] != "ready":
            for g in r["garments"]:
                counts[g["kind"]] += g["quantity"]
    return dict(
        orders=rows,
        count=len(rows),
        today=day,
        pending=sum(r["active"] for r in rows),
        due=sum(filters["today"](r) for r in rows),
        overdue=sum(r["overdue"] for r in rows),
        outstanding=money(
            sum(cents(r["balance"]) for r in rows if r["status"] != "cancelled")
        ),
        to_stitch=counts,
        customers=db.query(Customer).count(),
    )


def require(condition, message):
    if not condition:
        raise ValueError(message)


def apply(db, x, token):
    c = db.get(Customer, x.customer_id) if x.customer_id else None
    if x.customer_id:
        require(c, "Unknown customer")
    if x.action in ("create", "customer") and (not c or x.action == "customer"):
        require(x.name, "Name required")
        before = profile(c) if c else None
        if not c:
            c = Customer()
            db.add(c)
        c.name, c.phone, c.address, c.language = x.name, x.phone, x.address, x.language
        c.aliases = [Alias(name=a, normalized=norm(a)) for a in x.aliases if a]
        db.flush()
        if x.action == "customer":
            return before, profile(c)
    if x.action == "create":
        require(not x.order_id, "Cannot overwrite an order")
        o = Order(customer=c, language=x.language)
        if x.transcript:
            o.source = OrderTranscript(transcript=x.transcript)
        db.add(o)
        before = None
    else:
        require(x.order_id, "Choose an order")
        o = db.get(Order, x.order_id)
        require(o and (not c or o.customer_id == c.id), "Unknown order for customer")
        before = record(o)
        o.version += 1
    if x.action != "payment":
        require(
            x.delivery and x.total is not None and x.garments,
            "Delivery, total and garments required",
        )
        require(x.action == "create" or not x.amount, "Record payment separately")
        o.delivery, o.total, o.status, o.notes = (
            str(x.delivery),
            cents(x.total),
            x.status,
            x.notes,
        )
        o.garments = [
            Garment(
                **g.model_dump(exclude={"measurements"}),
                measurements=[
                    Measurement(name=k, value=str(v)) for k, v in g.measurements.items()
                ],
            )
            for g in x.garments
        ]
    paid = sum(p.amount for p in o.payments)
    amount = cents(x.amount)
    require(paid + amount <= o.total, "Payment exceeds total or remaining balance")
    if x.action == "payment":
        require(amount > 0 and o.status != "cancelled", "Invalid payment")
    if amount:
        kind = (
            "advance"
            if x.action == "create"
            else ("final" if paid + amount == o.total else "partial")
        )
        o.payments.append(Payment(amount=amount, kind=kind, token=token))
    db.flush()
    return before, record(o)


class Pending:
    def __init__(self, sid=None):
        self.sid = sid
        self.current = None

    def preview(self, x):
        self.current = None
        token = secrets.token_hex(12)
        with Session() as db:
            before, after = apply(db, x, token)
            self.current = (token, x, before)
            return dict(token=token, before=before, preview=after)

    def confirm(self, token):
        require(self.current and self.current[0] == token, "Review again before saving")
        _, x, expected = self.current
        self.current = None
        with Session.begin() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            before, after = apply(db, x, token)
            require(before == expected, "Record changed. Review again")
            db.add(
                Audit(
                    token=token,
                    action=x.action,
                    before=before,
                    after=after,
                    session_id=self.sid,
                )
            )
            return dict(saved=after)
