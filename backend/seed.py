from datetime import timedelta

from app.book import Change, Customer, Pending, Session, today


def seed():
    with Session() as db:
        if db.query(Customer).count():
            return
    for i, (name, alias, kind, days, status, total, amount) in enumerate(
        [
            ("Ananya Rao", "అనన్య", "blouse", 0, "ready", 1200, 600),
            ("Ravi Kumar", "రవి", "shirt", 1, "in_progress", 1600, 500),
            ("Meera Devi", "मीरा", "kurta", 3, "pending", 900, 300),
            ("Suresh Reddy", "సురేష్", "pant", -1, "in_progress", 800, 200),
            ("Lakshmi Rao", "లక్ష్మి", "salwar", 0, "ready", 1400, 1400),
            ("Arjun Das", "अर्जुन", "shirt", 4, "pending", 1100, 300),
        ][::-1]
    ):
        p = Pending()
        draft = p.preview(
            Change(
                action="create",
                name=name,
                aliases=[alias],
                phone="000000000" + str(i),
                delivery=today() + timedelta(days=days),
                total=total,
                amount=amount,
                status=status,
                garments=[
                    dict(
                        kind=kind,
                        unit="in",
                        measurements={"waist": 32, "length": 40}
                        if kind == "pant"
                        else {"chest": 38, "length": 28, "shoulder": 17},
                    )
                ],
            )
        )
        p.confirm(draft["token"])


if __name__ == "__main__":
    seed()
