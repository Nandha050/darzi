"""Keyless speech commands. Only explicit confirmation can commit a proposal."""

import calendar
import re
from datetime import date, timedelta

from .book import Change, Pending, Session, lookup, norm, report, today

KINDS = {
    "shirt": "shirts?|షర్ట్|షర్టు?|చొక్కా|शर्ट",
    "pant": "pants?|trousers?|ప్యాంట్|ప్యాంటు?|पैंट",
    "blouse": "blouses?|బ్లౌజ్|ब्लाउज",
    "kurta": "kurtas?|కుర్తా|कुर्ता",
    "salwar": "salwar|సల్వార్|सलवार",
}
FIELDS = {
    "chest": "chest|ఛాతీ|చాతీ|చాతి|ఛాతి|చెస్ట్|छाती",
    "length": "length|పొడవు|लंबाई",
    "waist": "waist|నడుము|कमर",
    "shoulder": "shoulders?|భుజం|कंधा",
    "sleeve": "sleeve(?: length)?|చేయి|आस्तीन",
    "neck": "neck|మెడ|गला",
    "hip": "hips?",
    "bust": "bust",
    "inseam": "inseam",
    "cuff": "cuff",
}
YES = {
    "yes",
    "yes please",
    "confirm",
    "save",
    "save it",
    "yes save it",
    "avunu",
    "sare",
    "haan",
    "ha",
    "theek hai",
    "అవును",
    "సరే",
    "సేవ్ చేయి",
    "हाँ",
    "हां",
    "ठीक है",
}
NO = {"cancel", "no", "stop", "వద్దు", "రద్దు", "नहीं", "रद्द"}
NUM = r"(\d+(?:\.\d+)?)"
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
NUMBERS = {word: i for i, word in enumerate(ONES)}
NUMBERS.update(
    {
        w: 10 * i
        for i, w in enumerate(
            "twenty thirty forty fifty sixty seventy eighty ninety".split(), 2
        )
    }
)


def spoken_number(match):
    words = match.group().replace("-", " ").split()
    if all(w in ONES[:10] for w in words):
        return "".join(str(NUMBERS[w]) for w in words)
    n = total = 0
    for w in words:
        if w == "thousand":
            total += n * 1000
            n = 0
        elif w == "hundred":
            n *= 100
        elif w != "and":
            n += NUMBERS[w]
    return str(total + n)


TE_ONES = "సున్నా ఒకటి రెండు మూడు నాలుగు ఐదు ఆరు ఏడు ఎనిమిది తొమ్మిది పది పదకొండు పన్నెండు పదమూడు పద్నాలుగు పదిహేను పదహారు పదిహేడు పద్దెనిమిది పంతొమ్మిది".split()
TE_NUMBERS = {word: n for n, word in enumerate(TE_ONES)}
TE_NUMBERS.update(
    {
        word: n * 10
        for n, word in enumerate("ఇరవై ముప్పై నలభై యాభై అరవై డెబ్బై ఎనభై తొంభై".split(), 2)
    }
)
TE_NUMBERS.update({"ముప్పయ": 30, "ఎనమిది": 8, "తోమిది": 9})
TE_DIGIT = "|".join(TE_NUMBERS)
TE_AMOUNT = re.compile(
    rf"(?<![ఀ-౿])(?:(?P<hundreds>{TE_DIGIT})\s+వంద(?:లు|ల|వు|వ)?|"
    rf"(?P<tens>{TE_DIGIT})(?:\s+(?P<ones>{'|'.join(TE_ONES[1:10])}))?)(?![ఀ-౿])"
)


def telugu_numbers(text):
    def number(m):
        if m["hundreds"]:
            return str(100 * TE_NUMBERS[m["hundreds"]])
        tens = TE_NUMBERS[m["tens"]]
        if not m["ones"]:
            return str(tens)
        if tens < 20 or tens % 10:
            return m[0]
        return str(tens + TE_NUMBERS[m["ones"]])

    return TE_AMOUNT.sub(number, text)


def clean(text):
    s = telugu_numbers(norm(text)).strip(" .?!।,")
    s = re.sub(r"\byes,\s+", "yes ", s)
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)
    s = re.sub(r"(?<=\d)\s*(?:”|\")", " inches", s)
    s = re.sub(r"\b(?:rupees|rs\.?)\s*(?=\d)", "", s)
    words = "|".join(NUMBERS)
    s = re.sub(
        r"\b(?:"
        + words
        + r")(?:(?:[ -](?:hundred|thousand|"
        + words
        + r"))|(?: and (?:"
        + words
        + r")))*\b",
        spoken_number,
        s,
    )
    for word, n in {
        "पाँच सौ": 500,
    }.items():
        s = s.replace(word, str(n))
    return s


def find(pattern, s):
    m = re.search(pattern, s)
    return m[1] if m else None


def delivery(s):
    d = today()
    if re.search("tomorrow|రేపు|कल", s):
        return str(d + timedelta(days=1))
    if re.search("today|ఈరోజు|आज", s):
        return str(d)
    iso = find(r"(\d{4}-\d\d-\d\d)", s)
    if iso:
        return str(date.fromisoformat(iso))
    for i, day in enumerate(calendar.day_name):
        if day.lower() in s:
            return str(d + timedelta(days=(i - d.weekday()) % 7 or 7))
    for names in (
        "జనవరి ఫిబ్రవరి మార్చి ఏప్రిల్ మే జూన్ జూలై ఆగస్టు సెప్టెంబర్ అక్టోబర్ నవంబర్ డిసెంబర్",
        "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर",
    ):
        for index, name in enumerate(names.split(), 1):
            s = s.replace(name, calendar.month_name[index].lower())
    for i, month in enumerate(calendar.month_name[1:], 1):
        m = re.search(
            r"(?:(\d{1,2})(?:st|nd|rd|th)?\s+)?"
            + month.lower()
            + r"(?:\s+(\d{1,2})(?:st|nd|rd|th)?\b)?(?:,?\s+(\d{4}))?",
            s,
        )
        if m and (m[1] or m[2]):
            value = date(int(m[3] or d.year), i, int(m[1] or m[2]))
            if not m[3] and value < d:
                value = value.replace(year=d.year + 1)
            return str(value)


def extract(s, draft):
    name = find(
        r"(?:customer(?: name)?|new order for|order for|కస్టమర్|ग्राहक)\s+(?:is\s+)?(.+?)(?=[,.:]|\s+(?:mobile|phone|address|one|two|\d|shirt|pant|total|delivery|ఒక|एक)|$)",
        s,
    )
    if name:
        draft["name"] = name.title()
    phone = find(r"(?:phone|mobile)(?: number)?\s*([\d -]+)", s)
    if phone:
        draft["phone"] = re.sub(r"\D", "", phone)
    address = find(r"address (.+?)(?=[,.]| one | two | shirt | pant |$)", s)
    if address:
        draft["address"] = address.title()
    for k, words in [
        ("total", "total(?: amount)?|మొత్తం|कुल"),
        ("amount", "advance|అడ్వాన్స్|एडवांस"),
    ]:
        v = find(r"(?:" + words + r")(?: is| of)?[:, ₹]*" + NUM, s) or find(
            NUM + r"\s*(?:" + words + r")", s
        )
        if v:
            draft[k] = v
    when = delivery(s)
    if when:
        draft["delivery"] = when
    if re.search(r"\bcm\b|centimet", s) and re.search(r"inch|అంగుళ|इंच", s):
        raise ValueError("Specify one measurement unit at a time")
    unit = (
        "cm"
        if re.search(r"\bcm\b|centimet", s)
        else "in"
        if re.search(r"inch|అంగుళ|इंच", s)
        else ""
    )
    items = draft.setdefault("garments", [])
    current = items[0] if len(items) == 1 else None
    patterns = {
        **KINDS,
        **{
            k: "(?:" + v + r")(?: is| to| from \d+ to)?[:, ]*" + NUM
            for k, v in FIELDS.items()
        },
    }
    events = []
    for k, p in patterns.items():
        for m in re.finditer(r"(?<![a-z])(?:" + p + r")(?![a-z])", s):
            events.append((m.start(), k, m))
    for pos, k, m in sorted(events):
        if k in KINDS:
            current = next((g for g in items if g["kind"] == k), None)
            if current is None:
                current = dict(
                    kind=k,
                    original=m[0],
                    measurements={},
                    unit=unit,
                    instructions="",
                    quantity=1,
                )
                items.append(current)
            qty = find(r"(?:^|[, ]+)(one|two|three|[1-9])\s+$", s[:pos])
            if qty:
                current["quantity"] = {"one": 1, "two": 2, "three": 3}.get(qty, qty)
        else:
            if current is None:
                raise ValueError("Choose a garment first")
            if unit and current.get("unit") and unit != current["unit"]:
                raise ValueError("Check measurement units")
            current["measurements"][k] = m[1]
    for item in items:
        if unit and not item.get("unit"):
            item["unit"] = unit
        if item["kind"] == "shirt":
            notes = re.findall(
                r"full sleeves?|full hands|half sleeves?|1 pocket|2 pockets", s
            )
            if notes:
                item["instructions"] = ", ".join(notes)
    return draft


class Commands(Pending):
    def __init__(self, lang, sid):
        super().__init__(sid)
        self.lang = lang
        self.cid = None
        self.draft = None
        self.new_customer = False

    def tr(self, en, te, hi):
        return {"en": en, "te": te, "hi": hi}[self.lang]

    def decision(self, token):
        result = self.confirm(token)
        self.cid = result["saved"]["customer_id"]
        self.draft = None
        return result, self.tr(
            "Saved. Balance", "నమోదైంది. బాకీ", "सहेजा गया। बकाया"
        ) + " ₹" + result["saved"]["balance"]

    def handle(self, text):
        s = clean(text)
        if s in NO:
            self.current = self.draft = None
            return {"cancelled": True}, self.tr("Cancelled", "రద్దయింది", "रद्द किया")
        if s in YES:
            if self.current:
                return self.decision(self.current[0])
            return {}, self.tr(
                "Nothing to confirm", "నిర్ధారించడానికి ఏమీ లేదు", "पुष्टि के लिए कुछ नहीं है"
            )
        self.current = None
        tr = self.tr
        create = re.search(
            r"new (?:customer|order)|customer name|^(?:create |add )?(?:an? )?order for|కొత్త ఆర్డర్|కొత్త కస్టమర్|नया ऑर्डर|नया ग्राहक",
            s,
        )
        if self.draft and re.search(r"^(?:who |show |what |how |when |find )", s):
            self.draft = None
        if create or self.draft:
            if create:
                self.draft = {"action": "create", "language": self.lang}
                self.new_customer = bool(
                    re.search("new customer|కొత్త కస్టమర్|नया ग्राहक", s)
                )
            draft = extract(s, self.draft)
            draft["transcript"] = (draft.get("transcript", "") + " " + text).strip()
            if draft.get("name") and not self.new_customer:
                with Session() as db:
                    matches = [c for c in lookup(db, draft["name"]) if c["exact"]]
                if draft.get("phone"):
                    matches = [c for c in matches if c["phone"] == draft["phone"]]
                if len(matches) > 1:
                    return {"matches": matches}, tr(
                        "Say mobile and the number",
                        "మొబైల్ నంబర్ చెప్పండి",
                        "मोबाइल नंबर बताइए",
                    )
                if matches:
                    draft["customer_id"] = matches[0]["customer_id"]
                else:
                    draft.pop("customer_id", None)
            missing = [
                tr("name", "పేరు", "नाम"),
                tr("garment", "దుస్తులు", "कपड़ा"),
                tr("total", "మొత్తం", "कुल"),
                tr("delivery date", "డెలివరీ తేదీ", "तारीख"),
            ]
            needs = [
                label
                for label, k in zip(missing, ["name", "garments", "total", "delivery"])
                if not draft.get(k)
            ]
            if any(g["measurements"] and not g["unit"] for g in draft["garments"]):
                needs.append(tr("inches or cm", "అంగుళాలు లేదా సెం.మీ", "इंच या सेंटीमीटर"))
            if needs:
                msg = tr("Please specify ", "చెప్పండి ", "बताएँ ") + ", ".join(needs)
                return {"partial": msg}, msg
            return self.propose(draft)
        with Session() as db:
            people = lookup(db)

            def mentioned(c):
                return any(
                    re.search(r"(?<!\w)" + re.escape(norm(v)) + r"(?!\w)", s)
                    for v in [c["name"], *c["aliases"], c["phone"]]
                    if v
                )

            hits = [c for c in people if mentioned(c)]
            if not hits:
                hits = [
                    c for c in people if mentioned(dict(c, name=c["name"].split()[0]))
                ]
            if len(hits) > 1:
                self.cid = None
                return {"matches": hits}, tr(
                    "Which customer? Say their phone number.",
                    "ఫోన్ నంబర్ చెప్పండి",
                    "फ़ोन नंबर बताइए",
                )
            if hits:
                self.cid = hits[0]["customer_id"]
            period = next(
                (
                    k
                    for k, p in [
                        ("overdue", "overdue|గడువు|देरी"),
                        ("tomorrow", "tomorrow|రేపు|कल"),
                        ("today", "today|ఈరోజు|आज"),
                        ("week", "this week"),
                        ("pending", "pending|పెండింగ్|बाकी ऑर्डर"),
                    ]
                    if re.search(p, s)
                ),
                None,
            )
            payment = find(
                r"(?:paid|gave|payment(?: of)?|received)(?: another| me)?[ ₹]*" + NUM, s
            ) or find(NUM + r"\s*(?:రూపాయలు |रुपये )?(?:ఇచ్చాడు|చెల్లించారు|दिए|दिया)", s)
            change = re.search("change|correct|update|mark|మార్చు|बदलो", s)
            if (
                not payment
                and not change
                and not hits
                and (
                    period or re.search("outstanding|customers owe|మొత్తం బాకీ|कुल बकाया", s)
                )
            ):
                data = report(db, period=period or "all")
                self.cid = None
                if not period:
                    return data, tr("Outstanding", "బాకీ", "बकाया") + " ₹" + data[
                        "outstanding"
                    ]
                return data, str(data["count"]) + tr(
                    " orders. ", " ఆర్డర్లు. ", " ऑर्डर। "
                ) + ", ".join(o["name"] for o in data["orders"])
            follow = re.search(
                r"\b(his|her|their|it|he|she|that|this)\b|అతని|ఆమె|उसका|उसकी", s
            )
            if (
                not hits
                and not follow
                and not re.match(
                    r"^(balance|when is delivery|how much is left|change (?:the )?(?:chest|waist|length|delivery)|బాకీ|बाकी)\b",
                    s,
                )
            ):
                self.cid = None
            if not self.cid:
                return {"matches": []}, tr(
                    "Say a customer name or start with new order for.",
                    "కస్టమర్ పేరు చెప్పండి",
                    "ग्राहक का नाम बताइए",
                )
            data = report(db, customer_id=self.cid)
        rows = data["orders"]
        if not rows:
            return data, tr("No orders", "ఆర్డర్లు లేవు", "कोई ऑर्डर नहीं")
        active = [o for o in rows if o["active"]]
        o = (active or rows)[0]
        fields = [k for k, p in FIELDS.items() if re.search(p, s)]
        correction = any(
            re.search("(?:" + FIELDS[k] + r") (?:is |to )?\d", s) for k in fields
        )
        if re.match(r"^(?:what|when|how|did|is|has|was)\b", s):
            payment = change = correction = None
        if payment or change or correction:
            if len(active) != 1:
                return data, tr("Select the order manually", "ఆర్డర్ ఎంచుకోండి", "ऑर्डर चुनें")
            if payment:
                return self.propose(
                    dict(action="payment", order_id=o["order_id"], amount=payment)
                )
            edit = {
                k: o[k]
                for k in [
                    "order_id",
                    "delivery",
                    "status",
                    "total",
                    "notes",
                    "garments",
                ]
            }
            edit["action"] = "edit"
            if "delivered" in s:
                edit["status"] = "delivered"
            else:
                if (
                    len(o["garments"]) > 1
                    and fields
                    and not any(re.search(p, s) for p in KINDS.values())
                ):
                    matches = [
                        g for g in o["garments"] if fields[0] in g["measurements"]
                    ]
                    if len(matches) != 1:
                        return data, tr("Which garment?", "ఏ దుస్తులు?", "कौन सा कपड़ा?")
                    s = matches[0]["kind"] + " " + s
                extract(s, edit)
            return self.propose(edit)
        answer = o["name"] + ". "
        if re.search("phone|mobile|ఫోన్|फ़ोन", s):
            answer += o["phone"] or "—"
        elif re.search("advance|అడ్వాన్స్|एडवांस", s):
            answer += "₹" + next(
                (p["amount"] for p in o["payments"] if p["kind"] == "advance"), "0"
            )
        elif fields or re.search("measurement|కొలత|नाप", s):
            answer += ", ".join(
                g["kind"] + " " + k + " " + v + " " + g["unit"]
                for g in o["garments"]
                for k, v in g["measurements"].items()
                if not fields or k in fields
            ) or tr("No measurement", "కొలత లేదు", "नाप नहीं है")
        else:
            answer += (
                tr("Delivery ", "డెలివరీ ", "डिलीवरी ")
                + o["delivery"]
                + tr(". Balance ", ". బాకీ ", "। बकाया ")
                + "₹"
                + o["balance"]
            )
        return data, answer

    def propose(self, draft):
        result = self.preview(Change.model_validate(draft))
        o = result["preview"]
        summary = (
            self.tr("Payment", "చెల్లింపు", "भुगतान") + " ₹" + str(draft["amount"])
            if draft["action"] == "payment"
            else ", ".join(str(g["quantity"]) + " " + g["kind"] for g in o["garments"])
            + ". ₹"
            + o["total"]
        )
        msg = (
            o["name"]
            + ". "
            + summary
            + ". "
            + o["delivery"]
            + ". "
            + self.tr("Balance", "బాకీ", "बकाया")
            + " ₹"
            + o["balance"]
            + ". "
            + self.tr("Save it?", "సేవ్ చేయాలా?", "सहेजें?")
        )
        return result, msg
