import os
import tempfile
from datetime import timedelta
from pathlib import Path

import pytest

temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = "sqlite:///" + Path(temp.name, "test.db").as_posix()
import json

from fastapi.testclient import TestClient

from app.book import Change, Pending, Session, lookup, report, today
from app.database import Audit, Base, engine
from app.main import app
from app.voice import Agent, config

api = TestClient(app)


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.setenv("DARZI_MODEL", "off")
    monkeypatch.setenv("GROQ_API_KEY", "")
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def sample(**kw):
    return Change.model_validate(
        dict(
            action="create",
            name="Nanda",
            aliases=["నందా"],
            total="1500.25",
            amount=500,
            delivery=str(today() - timedelta(days=1)),
            garments=[
                dict(
                    kind="shirt",
                    unit="in",
                    measurements={"chest": 38, "cuff depth": 2.5},
                ),
                dict(kind="pant", unit="in", measurements={"waist": 32}),
            ],
        )
        | kw
    )


def save(x):
    p = Pending()
    return p.confirm(p.preview(x)["token"])["saved"]


def test_order():
    row = save(sample())
    assert row["overdue"] and row["balance"] == "1000.25"
    with Session() as db:
        assert lookup(db, "నందా")[0]["exact"]
        assert report(db, period="overdue")["count"] == 1
        assert report(db)["to_stitch"] == {"shirt": 1, "pant": 1}
    assert (
        api.get("/api/orders/1").json()["garments"][0]["measurements"]["cuff depth"]
        == "2.5"
    )
    save(sample())
    assert len(api.get("/api/customers?q=Nanda").json()) == 2


def test_reuse_and_edit():
    old = save(sample())
    save(sample(customer_id=1, garments=old["garments"]))
    new = sample(action="edit", amount=0, order_id=2, delivery=today())
    new.garments[0].measurements["chest"] = 40
    assert save(new)["delivery"] == str(today())
    rows = api.get("/api/customers/1/orders").json()["orders"]
    assert [o["garments"][0]["measurements"]["chest"] for o in rows] == ["40", "38"]


def test_payment():
    save(sample())
    token = api.post(
        "/api/preview", json=dict(action="payment", order_id=1, amount=300)
    ).json()["token"]
    body = dict(token=token, confirm=True)
    assert api.post("/api/decision", json=body).json()["saved"]["balance"] == "700.25"
    assert api.post("/api/decision", json=body).status_code == 409
    assert len(api.get("/api/orders/1/payments").json()) == 2
    assert api.get("/api/dashboard").json()["outstanding"] == "700.25"


@pytest.mark.parametrize("amount", [-2, 0, 1001, "0.005"])
def test_invalid(amount):
    save(sample())
    with pytest.raises(ValueError):
        save(Change(action="payment", order_id=1, amount=amount))
    assert api.get("/api/dashboard").json()["outstanding"] == "1000.25"


def test_rollback():
    with pytest.raises(ValueError):
        save(sample(amount=1800))
    with Session() as db:
        assert not lookup(db) and not report(db)["count"]
    save(sample())
    p = Pending()
    x = Change(action="payment", order_id=1, amount=10)
    draft = p.preview(x)
    save(x)
    with pytest.raises(ValueError):
        p.confirm(draft["token"])
    with Session() as db:
        assert report(db)["outstanding"] == "990.25"
        assert db.query(Audit).count() == 2


def test_voice_tools():
    assert config("te").tools
    agent = Agent()
    args = dict(change=sample().model_dump_json())
    token = agent.call("prepare", args)["token"]
    assert "error" in agent.call("confirm", dict(token=token))
    agent.turn += 1
    assert agent.call("confirm", dict(token=token))["saved"]["order_id"] == 1
    assert "error" in agent.call("confirm", dict(token=token))
    assert Agent().call("search", dict(query="నందా"))["matches"][0]["name"] == "Nanda"
    assert (
        Agent().call("read_book", dict(filters='{"customer_id":1}'))["outstanding"]
        == "1000.25"
    )
    token = agent.call("prepare", args)["token"]
    agent.call("cancel", {})
    agent.turn += 1
    assert "error" in agent.call("confirm", dict(token=token))


def test_no_credentials(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with api.websocket_connect(
        "/api/live", headers={"origin": "http://localhost:5173"}
    ) as ws:
        assert ws.receive_json() == {"fatal": "key"}


def test_live_sdk_wire_format(monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock, MagicMock

    from google.genai import types

    from app.voice import MODEL, live_client

    socket = AsyncMock()
    socket.recv.side_effect = [
        b'{"setupComplete":{}}',
        b'{"toolCall":{"functionCalls":[{"id":"a","name":"search","args":{"query":"Nanda"}}]}}',
        b'{"serverContent":{"turnComplete":true}}',
    ]
    transport = MagicMock()
    transport.return_value.__aenter__.return_value = socket
    monkeypatch.setattr("google.genai.live.ws_connect", transport)

    async def exercise():
        async with live_client("offline-test") as client:
            async with client.live.connect(model=MODEL, config=config("te")) as live:
                await live.send_realtime_input(
                    audio=types.Blob(data=b"\x00\x00", mime_type="audio/pcm;rate=16000")
                )
                async for event in live.receive():
                    if event.tool_call:
                        f = event.tool_call.function_calls[0]
                        await live.send_tool_response(
                            function_responses=[
                                types.FunctionResponse(
                                    id=f.id,
                                    name=f.name,
                                    response=Agent().call(f.name, f.args),
                                )
                            ]
                        )

    asyncio.run(exercise())
    assert (
        transport.call_args.args[0]
        == "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
    )
    setup, audio, result = [
        json.loads(call.args[0]) for call in socket.send.call_args_list
    ]
    assert "search" in {
        f["name"] for f in setup["setup"]["tools"][0]["functionDeclarations"]
    }
    assert (
        types.LiveClientMessage.model_validate(audio).realtime_input.audio.mime_type
        == "audio/pcm;rate=16000"
    )
    assert types.LiveClientMessage.model_validate(
        result
    ).tool_response.function_responses[0].response == {"matches": []}


@pytest.mark.parametrize(
    "message,expected",
    [
        (
            "1008 The Gemini API free tier is not available for this project.",
            "freeTier",
        ),
        ("HTTP 404", "liveModel"),
        ("API key not valid", "invalidKey"),
        ("429 RESOURCE_EXHAUSTED", "quota"),
        ("Network unavailable", "connection"),
    ],
)
def test_voice_failure(monkeypatch, message, expected):
    def reject(key):
        raise RuntimeError(message)

    monkeypatch.setenv("GEMINI_API_KEY", "offline-test")
    monkeypatch.setattr("app.voice.live_client", reject)
    with api.websocket_connect(
        "/api/live", headers={"origin": "http://localhost:5173"}
    ) as ws:
        assert ws.receive_json() == {"fatal": expected}


def test_keyless_session(monkeypatch):
    monkeypatch.setenv("VOICE_PROVIDER", "browser")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    assert api.get("/api/health").json() == {"voice": True, "provider": "browser"}
    with api.websocket_connect(
        "/api/assistant?lang=en", headers={"origin": "http://localhost:5173"}
    ) as ws:
        assert ws.receive_json()["ready"]

        def ask(text):
            ws.send_json({"text": text})
            response = {}
            while not response.get("done"):
                response.update(ws.receive_json())
            return response

        assert "partial" in ask(
            "New order for Nanda, one shirt and one pant, shirt chest 38 inches, pant waist 32"
        )
        draft = ask("Total 1500 advance 500 delivery tomorrow")
        assert draft["preview"]["balance"] == "1000"
        assert api.get("/api/dashboard").json()["count"] == 0
        assert ask("Yes")["saved"]["order_id"] == 1
        assert "32" in ask("What is his waist measurement?")["assistant"]
        assert (
            ask("Change his chest to 40 inches")["preview"]["garments"][0][
                "measurements"
            ]["chest"]
            == "40"
        )
        assert ask("Confirm")["saved"]["version"] == 2
        assert ask("Nanda paid 300")["preview"]["balance"] == "700"
        assert ask("yes")["saved"]["balance"] == "700"
        assert "saved" not in ask("yes")
        assert ask("Who has a delivery tomorrow?")["count"] == 1
        assert ask("Nanda paid 800")["error"]
        assert ask("Show Nanda's details")["orders"][0]["balance"] == "700"


def test_silent_dictation_and_language(monkeypatch):
    from app.understand import Intent

    captured = []

    async def interpret(text, context, lang):
        captured.append((text, context, lang))
        if "ఎంత" in text:
            return Intent(
                language="te", action="customer", name="రాము", question="balance"
            )
        return Intent(
            language="te",
            action="create",
            name="రాము",
            address="విజయవాడ",
            total="900",
            amount="200",
            delivery="రేపు",
            garments=[
                dict(
                    kind="shirt",
                    original="చొక్కా",
                    instructions="ఒక జేబు",
                    unit="in",
                    sizes=[dict(field="chest", value=38)],
                )
            ],
        )

    monkeypatch.setattr("app.understand.interpret", interpret)
    monkeypatch.setenv("DARZI_MODEL", "test")
    monkeypatch.setenv("VOICE_PROVIDER", "browser")
    with api.websocket_connect(
        "/api/assistant?lang=en", headers={"origin": "http://localhost:5173"}
    ) as ws:
        assert ws.receive_json()["greeting"] == "Start talking."

        def finish(phrase):
            ws.send_json({"resume": True})
            ws.send_json({"fragment": phrase})
            response = {}
            while not response.get("done"):
                response.update(ws.receive_json())
            return response

        for part in ["మొత్తం 900, 200 ఇచ్చారు", "రాము విజయవాడ చొక్కా ఒక జేబు", "ఛాతీ 38 inches రేపు"]:
            ws.send_json({"fragment": part})
            assert list(ws.receive_json()) == ["dictation"]
            assert not captured
        preview = finish("ఓవర్")
        assert len(captured) == 1 and captured[0][2] == "te"
        assert preview["preview"]["balance"] == "700" and preview["language"] == "te"
        saved = finish("అవును")["saved"]
        assert (
            saved["address"] == "విజయవాడ"
            and saved["garments"][0]["instructions"] == "ఒక జేబు"
        )
        response = finish("రాము ఇంకా ఎంత ఇవ్వాలి? ఆపు")
        assert "₹700" in response["assistant"] and response["language"] == "te"


@pytest.mark.parametrize(
    "phrase,lang",
    [
        ("Ravi ki entha balance undi?", "te"),
        ("Ravi ka kitna baaki hai?", "hi"),
        ("రవి కొలతలు చెప్పు", "te"),
        ("रवि का नाप बताओ", "hi"),
        ("When is his delivery?", "en"),
    ],
)
def test_language(phrase, lang):
    from app.understand import language

    assert language(phrase, "en") == lang


def test_finish_words_only_at_end():
    from app.dictation import Dictation

    turn = Dictation()
    assert turn.accept("Make it a little over 38 inches") is None
    assert (
        turn.accept("and a pocket. Stop.")
        == "Make it a little over 38 inches and a pocket."
    )
    assert turn.accept("रवि का नाप बताओ। स्टॉप") == "रवि का नाप बताओ।"
    assert turn.accept("రేపు ఆర్డర్లు ఆపు") == "రేపు ఆర్డర్లు"


def test_tenglish_stop_and_loop_rejection():
    from app.dictation import Dictation, usable, romanize

    assert not usable("आप भी भी भी भी भी भी भी", "auto")
    assert not usable("la la la la la la", "auto")
    assert not usable("لکھیں کوئی بات", "auto")
    assert not usable("यह मेरा नाम है", "tenglish")
    assert usable("Ravi ki shirt 38 inches", "tenglish")
    assert romanize("రేపు 38 inches", "tenglish") == "repu 38 inches"
    for word in [
        "stop",
        "Stop!",
        "over",
        "స్టాప్",
        "ओवर",
        "stop please",
        "స్టాప్‌",
        "aapandi",
    ]:
        turn = Dictation()
        assert turn.accept("Ravi ki entha balance") is None
        assert turn.accept(word) == "Ravi ki entha balance"


def test_finish_releases_mic_and_rejects_queued_noise(monkeypatch):
    monkeypatch.setenv("VOICE_PROVIDER", "browser")
    with api.websocket_connect(
        "/api/assistant?speech=tenglish", headers={"origin": "http://localhost:5173"}
    ) as ws:
        assert ws.receive_json()["language"] == "te"
        ws.send_json({"fragment": "भी भी भी भी भी"})
        assert ws.receive_json() == {"speechError": "unclear"}
        ws.send_json({"fragment": "Who has a delivery tomorrow?"})
        assert ws.receive_json()["dictation"]
        ws.send_json({"finish": True})
        event = ws.receive_json()
        assert (
            event["paused"] and event["done"] and event["speechError"] == "incomplete"
        )
        ws.send_json({"fragment": "background speech"})
        ws.send_json({"resume": True})
        ws.send_json({"fragment": "Ravi"})
        assert ws.receive_json() == {"dictation": "Ravi"}


def test_prior_name_preserved(monkeypatch):
    from app.understand import Tailor, Intent
    import asyncio

    monkeypatch.setenv("DARZI_MODEL", "test")

    async def extract(text, context, lang):
        return Intent(
            language="te",
            action="create",
            name="Nanda" if not context else "",
            garments=[dict(kind="shirt")],
            total="900",
            delivery="tomorrow" if context else "",
        )

    session = Tailor("te", None)
    session.extractor = extract
    assert "partial" in asyncio.run(session.respond("Nanda ki oka shirt, 900"))[0]
    assert asyncio.run(session.respond("repu"))[0]["preview"]["name"] == "Nanda"


def test_mixed_language_reads_and_payment(monkeypatch):
    import asyncio

    from app.understand import Tailor

    save(sample(name="Ravi Kumar", aliases=["రవి"]))
    monkeypatch.setenv("DARZI_MODEL", "test")

    async def check():
        tailor = Tailor("en", None)
        for sentence, lang, expected in [
            ("Show Ravi's measurements", "en", "38 in"),
            ("Ravi ki entha balance undi?", "te", "1000.25"),
            ("रवि का नाप बताओ", "hi", "छाती 38 इंच"),
            ("Ravi ka kitna baaki hai?", "hi", "1000.25"),
            ("How much do customers owe me?", "en", "1000.25"),
        ]:
            data, answer = await tailor.respond(sentence)
            assert tailor.lang == lang and expected in answer
            assert "preview" not in data
        data, _ = await tailor.respond("Ravi gave me another 300 today")
        assert data["preview"]["balance"] == "700.25"
        assert api.get("/api/dashboard").json()["outstanding"] == "1000.25"

    asyncio.run(check())


def test_spoken_numbers_and_cancellation():
    from app.commands import Commands

    assistant = Commands("en", None)
    proposal, _ = assistant.handle(
        "New order for Nanda, one shirt, chest thirty-eight inches, total nine hundred, advance two hundred, delivery tomorrow"
    )
    assert proposal["preview"]["balance"] == "700"
    assert proposal["preview"]["garments"][0]["measurements"] == {"chest": "38"}
    assistant.handle("cancel")
    assert "saved" not in assistant.handle("yes")[0]
    assert api.get("/api/dashboard").json()["count"] == 0


@pytest.mark.parametrize("status", [None, 401, 402, 403, 429])
def test_whisper_socket(monkeypatch, status):
    monkeypatch.setenv("VOICE_PROVIDER", "sarvam" if status else "whisper")
    if status:
        monkeypatch.setattr("app.alternative._rejected_key", None)
        monkeypatch.setenv("SARVAM_API_KEY", "test-only")
        tmp_path = Path(temp.name)
        monkeypatch.setattr("app.alternative.MODEL", tmp_path)
        (tmp_path / "model.bin").touch()

        async def rejected(self, pcm):
            error = RuntimeError("rejected")
            error.status_code = status
            raise error

        monkeypatch.setattr("app.alternative.Sarvam.transcribe", rejected)

    def recognize(audio, lang, detect=True):
        assert audio.startswith(b"RIFF") and lang == "en"
        return "Who has a delivery tomorrow? Over."

    monkeypatch.setattr("app.alternative.recognize", recognize)
    save(sample(delivery=today() + timedelta(days=1)))
    with api.websocket_connect(
        "/api/assistant", headers={"origin": "http://localhost:5173"}
    ) as ws:
        assert ws.receive_json()["ready"]
        ws.send_bytes(bytes(16000))
        if status:
            assert ws.receive_json()["fallback"]
            if status in (401, 403):
                from app.alternative import provider

                assert provider() == "whisper"
                monkeypatch.setenv("SARVAM_API_KEY", "replacement")
                assert provider() == "sarvam"
        response = {}
        while not response.get("done"):
            response.update(ws.receive_json())
        assert response["count"] == 1
        assert "Nanda" in response["assistant"]


@pytest.mark.parametrize(
    "lang,command,yes",
    [
        ("te", "కొత్త కస్టమర్ రాము, ఒక షర్టు, ఛాతీ 38 అంగుళాలు, మొత్తం 900, రేపు", "అవును"),
        ("hi", "नया ग्राहक राम, एक शर्ट, छाती 38 इंच, कुल 900, कल", "हाँ"),
    ],
)
def test_local_languages(lang, command, yes):
    from app.commands import Commands

    session = Commands(lang, None)
    assert session.handle(command)[0]["preview"]["total"] == "900"
    assert (
        session.handle(yes)[0]["saved"]["garments"][0]["measurements"]["chest"] == "38"
    )


def test_sarvam_transport():
    import asyncio
    import base64

    import httpx

    from app.alternative import AsyncSarvamAI, Sarvam, wav

    def respond(req):
        if req.url.path == "/speech-to-text":
            assert b"RIFF" in req.content
            return httpx.Response(
                200,
                json={
                    "transcript": "Show Nanda",
                    "request_id": "sample",
                    "language_code": "en-IN",
                },
            )
        if req.url.path == "/text-to-speech":
            return httpx.Response(
                200,
                json={
                    "audios": [base64.b64encode(wav(bytes(320))).decode()],
                    "request_id": "sample",
                },
            )
        assert req.url.path == "/v1/chat/completions"
        body = json.loads(req.content)
        assert body["response_format"]["type"] == "json_object"
        m = dict(
            role="assistant",
            content=json.dumps(dict(language="en", action="customer", name="Nanda")),
        )
        return httpx.Response(
            200,
            json={
                "id": "sample",
                "object": "chat.completion",
                "model": body["model"],
                "created": 1,
                "choices": [{"index": 0, "message": m, "finish_reason": "stop"}],
                "usage": {
                    "prompt_tokens": 1,
                    "completion_tokens": 1,
                    "total_tokens": 2,
                },
            },
        )

    async def check():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
            client = AsyncSarvamAI(api_subscription_key="offline", httpx_client=http)
            adapter = Sarvam(client, "en", None)
            text = await adapter.transcribe(bytes(320))
            assert (await adapter.extract(text, "", "en")).name == "Nanda"
            assert await adapter.speak("No records.") == bytes(320)

    asyncio.run(check())


@pytest.mark.parametrize(
    "question",
    [
        "sai mesurments ivvu",
        "Sai measurements ivvu",
        "సాయి మెజర్మెంట్స్ ఇవ్వు",
        "సాయి measurements చెప్పు",
        "సాయి కొలతలు ఇవ్వు",
    ],
)
def test_measurement_read_interrupts_draft(question):
    import asyncio
    from app.understand import Tailor

    save(sample(name="Sai", aliases=[]))
    agent = Tailor("en", None)
    agent.unfinished = "new order"
    data, answer = asyncio.run(agent.respond(question))
    assert "38" in answer and "ఛాతీ" in answer
    assert data["orders"][0]["name"] == "Sai"
    assert not agent.current and not agent.unfinished


def test_native_transcript_round_trip(monkeypatch):
    import asyncio
    from app.understand import Tailor, Intent

    monkeypatch.setenv("DARZI_MODEL", "test")
    agent = Tailor("en", None)
    text = "కస్టమర్ పేరు సాయి, ఒక షర్ట్ chest 32 inches, మొత్తం 800 రేపు"

    async def extract(*args):
        return Intent(
            language="hi",
            action="create",
            name="Sai",
            total="800",
            delivery="tomorrow",
            garments=[
                dict(
                    kind="shirt",
                    original="shirt",
                    sizes=[dict(field="chest", value=32)],
                    unit="in",
                )
            ],
        )

    agent.extractor = extract
    proposal, _ = asyncio.run(agent.respond(text))
    saved = agent.confirm(proposal["token"])["saved"]
    row = api.get(f"/api/orders/{saved['order_id']}").json()
    assert row["transcript"] == text and row["order_language"] == "te"
    assert row["name"] == "సాయి" and row["garments"][0]["original"] == "షర్ట్"


@pytest.mark.parametrize("day", ["21 డిసెంబర్ 2026", "21 दिसंबर 2026"])
def test_original_script_delivery(day):
    from app.commands import delivery

    assert delivery(day) == "2026-12-21"


def test_spoken_telugu_amounts_and_sizes(monkeypatch):
    import asyncio
    from app.understand import Tailor, Intent

    monkeypatch.setenv("DARZI_MODEL", "test")
    agent = Tailor("en", None)
    original = (
        "రవికి ఒక షర్ట్ కావాలి. చాతి, ముప్పై ఎనిమిది అంగుళాలు. "
        "మొత్తం, తొమ్మిది వందవు. అడ్వాన్స్ రెండు వందలు. రేపు ఇవ్వాలి."
    )

    async def extract(text, context, lang):
        assert "38" in text and "900" in text and "200" in text
        return Intent(
            language="te",
            action="create",
            name="Ravi",
            total="900",
            amount="2",
            delivery="రేపు",
            garments=[
                dict(kind="shirt", unit="in", sizes=[dict(field="chest", value=17)])
            ],
        )

    agent.extractor = extract
    result, _ = asyncio.run(agent.respond(original))
    row = result["preview"]
    assert row["name"] == "రవి" and row["transcript"] == original
    assert row["balance"] == "700"
    assert row["garments"][0]["measurements"]["chest"] == "38"


def test_unknown_measurement_query_does_not_start_order():
    import asyncio
    from app.understand import Tailor

    agent = Tailor("en", None)
    data, _ = asyncio.run(agent.respond("Psi measurements I view"))
    assert data == {"matches": []} and not agent.draft


def test_whisper_retries_syllable_loops_without_prompt(monkeypatch):
    from types import SimpleNamespace
    from app.offline import decode
    from app.dictation import usable

    assert not usable("రవి కుమార్" + "లా" * 24, "te")
    assert not usable("రవికి బాకీ �", "te")
    assert usable("రవి కుమార్ 0000000004", "te")
    calls = []

    def transcribe(samples, **options):
        calls.append(options)
        text = "లా" * 20 if len(calls) == 1 else "రవికి బాకీ ఎంత?"
        return [
            SimpleNamespace(
                text=text, no_speech_prob=0.1, avg_logprob=-0.3, compression_ratio=1.3
            )
        ], None

    monkeypatch.setattr(
        "app.offline.load", lambda: SimpleNamespace(transcribe=transcribe)
    )
    assert decode(range(40000), "te", False) == "రవికి బాకీ ఎంత?"
    assert calls[0]["initial_prompt"] and calls[1]["initial_prompt"] is None


def test_missing_audio_cannot_submit_partial_order(monkeypatch):
    monkeypatch.setenv("VOICE_PROVIDER", "browser")
    with api.websocket_connect(
        "/api/assistant", headers={"origin": "http://localhost:5173"}
    ) as ws:
        assert ws.receive_json()["ready"]
        ws.send_json({"fragment": "new order for Ravi"})
        assert ws.receive_json()["dictation"]
        ws.send_json({"fragment": "లా" * 30})
        assert ws.receive_json()["speechError"] == "unclear"
        ws.send_json({"fragment": "total 900 over"})
        review = ws.receive_json()
        assert review["paused"] and review["speechError"] == "incomplete"
        assert review["dictation"] == "new order for Ravi total 900"
        ws.send_json({"resume": True})
        ws.send_json({"fragment": "Sai"})
        assert ws.receive_json() == {"dictation": "Sai"}


def test_fast_telugu_amount_recognition():
    from app.commands import clean

    assert clean("మొత్తం తోమిది వందవు. అడ్వాన్స్ రెండు వందలు") == "మొత్తం 900. అడ్వాన్స్ 200"


@pytest.mark.parametrize("saved_name", ["Vamsi", "Vamshi", "వంశీ", "Wamsi"])
@pytest.mark.parametrize(
    "phrase",
    ["Give me wamsi, measurements.", "wamsi masurments iivu", "వంశీ కొలతలు ఇవ్వు"],
)
def test_spoken_measurement_variants(saved_name, phrase):
    import asyncio
    from app.understand import Tailor

    save(sample(name=saved_name, aliases=[]))
    agent = Tailor("te", None)
    agent.unfinished = "customer name"
    data, answer = asyncio.run(agent.respond(phrase))
    assert data["orders"][0]["name"] == saved_name and "38" in answer
    assert not agent.current and not agent.unfinished


def test_missing_and_ambiguous_spoken_names():
    import asyncio
    from app.understand import Tailor

    agent = Tailor("te", None)
    phrase = "Give me wamsi, measurements."
    data, answer = asyncio.run(agent.respond(phrase))
    assert "wamsi" in answer and "దొరకలేదు" in answer
    save(sample(name="Vamsi", aliases=[]))
    save(sample(name="Vamshi", aliases=[]))
    data, answer = asyncio.run(agent.respond(phrase))
    assert "orders" not in data and not agent.current


def test_groq_structured_intent():
    import asyncio
    import httpx
    from app.alternative import groq_intent

    def reply(request):
        assert request.url.host == "api.groq.com"
        assert request.headers["authorization"] == "Bearer fake"
        body = json.loads(request.content)
        assert body["response_format"]["type"] == "json_schema"
        assert "వంశీ" in body["messages"][1]["content"]
        content = json.dumps(
            {
                "action": "customer",
                "language": "te",
                "name": "వంశీ",
                "question": "measurements",
            }
        )
        return httpx.Response(
            200, json={"choices": [{"message": {"content": content}}]}
        )

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as http:
            return await groq_intent(http, "fake", "వంశీ కొలతలు", "", "te")

    assert asyncio.run(run()).name == "వంశీ"


def test_streaming_partial_is_not_a_command(monkeypatch):
    from contextlib import asynccontextmanager
    import asyncio
    from types import SimpleNamespace
    import base64
    from app import alternative

    monkeypatch.setenv("VOICE_PROVIDER", "sarvam")
    monkeypatch.setenv("SARVAM_API_KEY", "fake-stream")
    monkeypatch.setenv("GROQ_API_KEY", "")
    received = bytearray()
    connections = []

    @asynccontextmanager
    async def connect(**kwargs):
        assert kwargs["model"] == "saaras:v4" and kwargs["mode"] == "codemix"
        assert kwargs["language_code"] == "auto"
        connections.append(kwargs)
        queue = asyncio.Queue()

        async def start(msg):
            assert msg.event == "speech_start"

        async def feed(msg):
            received.extend(base64.b64decode(msg.audio))
            await queue.put(
                SimpleNamespace(event="transcript.partial", text="Ravi over")
            )

        async def finish(msg):
            await queue.put(
                SimpleNamespace(event="transcript.final", text="Ravi", language="en-IN")
            )

        yield SimpleNamespace(
            recv=queue.get,
            send_realtime_speech_start=start,
            send_realtime_audio_input=feed,
            send_realtime_speech_end=finish,
        )

    monkeypatch.setattr(
        alternative,
        "AsyncSarvamAI",
        lambda **kwargs: SimpleNamespace(
            speech_to_text_realtime_streaming=SimpleNamespace(connect=connect)
        ),
    )
    with api.websocket_connect(
        "/api/assistant?stream=1", headers={"origin": "http://localhost:5173"}
    ) as ws:
        assert ws.receive_json()["ready"]
        for i in range(2):
            ws.send_bytes(b"abcd")
            assert ws.receive_json() == {"interim": "Ravi over"}
            ws.send_json({"segment": True})
            assert ws.receive_json() == {"interim": ""}
            assert ws.receive_json() == {"dictation": " ".join(["Ravi"] * (i + 1))}
    assert received == b"abcdabcd" and len(connections) == 1


def test_wrong_provider_key_never_reaches_sarvam(monkeypatch):
    from app.alternative import sarvam_key

    monkeypatch.setenv("SARVAM_API_KEY", "gsk_not-a-real-secret")
    assert not sarvam_key()
