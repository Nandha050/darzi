import asyncio
import base64
import io
import json
import wave
from contextlib import suppress

import httpx
from fastapi import WebSocketDisconnect
from sarvamai import AsyncSarvamAI

from .commands import NO, YES, clean
from .database import Conversation, Session, now, voice_setting
from .dictation import START, Dictation
from .offline import recognize
from .understand import Tailor, language
from .voice import Agent, config, tools


def provider():
    return voice_setting("VOICE_PROVIDER") or "browser"


def wav(pcm):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(16000)
        f.writeframes(pcm)
    return buffer.getvalue()


class Sarvam:
    def __init__(self, client, lang, sid):
        self.client = client
        self.lang = lang + "-IN"
        self.agent = Agent(sid)
        self.history = [
            dict(
                role="system",
                content=config(lang).system_instruction
                + " You cannot commit changes. The server handles yes/no and buttons. Use only one prepare per turn. After a preview ask for confirmation and stop.",
            )
        ]
        self.functions = []
        for spec in tools:
            if spec["name"] == "confirm":
                continue
            params = spec["parameters"]
            props = {k: dict(v, type="string") for k, v in params["properties"].items()}
            self.functions.append(
                dict(
                    type="function",
                    function=dict(
                        spec, parameters=dict(params, type="object", properties=props)
                    ),
                )
            )

    async def transcribe(self, pcm):
        result = await self.client.speech_to_text.transcribe(
            file=("speech.wav", wav(pcm), "audio/wav"),
            model="saaras:v4",
            language_code=self.lang,
            mode="transcribe",
        )
        return result.transcript.strip()

    async def speak(self, text):
        response = await self.client.text_to_speech.convert(
            text=text[:1200],
            language_code=self.lang,
            model="bulbul:v3",
            speaker="shubh",
            output_audio_codec="wav",
            speech_sample_rate=24000,
        )
        with wave.open(io.BytesIO(base64.b64decode(response.audios[0])), "rb") as f:
            return f.readframes(f.getnframes())

    async def ask(self, text, ws):
        self.agent.current = None
        self.history.append(dict(role="user", content=text))
        for _ in range(6):
            response = await self.client.chat.completions(
                model="sarvam-105b-conversations",
                messages=self.history,
                tools=self.functions,
                temperature=0.1,
            )
            message = response.choices[0].message
            self.history.append(message.model_dump(exclude_none=True))
            if not message.tool_calls:
                return message.content
            for call in message.tool_calls:
                name = call.function.name
                if name not in {
                    "search",
                    "read_book",
                    "prepare",
                    "cancel",
                    "show_draft",
                }:
                    raise ValueError("Invalid tool")
                result = self.agent.call(
                    name, json.loads(call.function.arguments or "{}")
                )
                await ws.send_json(result)
                self.history.append(
                    dict(
                        role="tool",
                        tool_call_id=call.id,
                        content=json.dumps(
                            {k: v for k, v in result.items() if k != "token"},
                            ensure_ascii=False,
                        ),
                    )
                )
        raise ValueError("Too many tool calls")


async def conversation(ws, lang):
    await ws.accept()
    mode = provider()
    cloud = mode == "sarvam"
    key = voice_setting("SARVAM_API_KEY")
    if cloud and not key:
        await ws.send_json({"fatal": "sarvamKey"})
        await ws.close()
        return
    with Session.begin() as db:
        row = Conversation(language=lang)
        db.add(row)
        db.flush()
        sid = row.id
    local = Tailor(lang, sid)
    recording = Dictation()
    try:
        async with httpx.AsyncClient(timeout=35) as http:
            remote = (
                Sarvam(
                    AsyncSarvamAI(api_subscription_key=key, httpx_client=http),
                    lang,
                    sid,
                )
                if cloud
                else None
            )
            agent = remote.agent if remote else local
            await ws.send_json(
                {"ready": True, "greeting": START[lang], "language": lang}
            )
            while True:
                msg = await asyncio.wait_for(ws.receive(), 150)
                if msg["type"] == "websocket.disconnect":
                    break
                data = json.loads(msg.get("text") or "{}")
                if data.get("replace"):
                    agent.current = None
                    local.unfinished = ""
                    local.draft = None
                    recording.parts.clear()
                text = str(data.get("text", data.get("fragment", ""))).strip()[:6000]
                if msg.get("bytes") and remote:
                    text = await remote.transcribe(msg["bytes"][:960000])
                elif msg.get("bytes") and mode == "whisper":
                    try:
                        text = await asyncio.to_thread(
                            recognize, wav(msg["bytes"][:960000]), local.lang
                        )
                    except Exception:
                        await ws.send_json({"speechError": "localError", "done": True})
                        continue
                if data.get("finish") and not recording.parts:
                    await ws.send_json({"done": True, "empty": True})
                    continue
                if data.get("token") or data.get("cancel"):
                    recording.parts.clear()
                else:
                    text = recording.accept(
                        text,
                        finish=bool(data.get("finish") or "text" in data),
                        confirmation=bool(agent.current),
                    )
                    if text is None:
                        await ws.send_json({"dictation": recording.transcript})
                        continue
                await ws.send_json({"dictation": ""})
                if text:
                    local.lang = language(text, local.lang)
                    await ws.send_json({"user": text})
                await ws.send_json({"working": True})
                result = {}
                try:
                    if data.get("cancel") or clean(text) in NO:
                        agent.current = None
                        local.unfinished = ""
                        result, answer = local.handle("cancel")
                    elif data.get("token") or clean(text) in YES:
                        token = data.get("token") or (
                            agent.current and agent.current[0]
                        )
                        if not token:
                            result, answer = local.handle("yes")
                        elif remote:
                            result = agent.confirm(token)
                            answer = (
                                local.tr(
                                    "Saved. Balance", "నమోదైంది. బాకీ", "सहेजा गया। बकाया"
                                )
                                + " ₹"
                                + result["saved"]["balance"]
                            )
                        else:
                            result, answer = local.decision(token)
                    elif not text:
                        answer = local.tr("Please repeat", "మళ్లీ చెప్పండి", "फिर से कहें")
                    elif remote:
                        remote.lang = local.lang + "-IN"
                        answer = await remote.ask(text, ws)
                    else:
                        result, answer = await local.respond(text)
                except (ValueError, KeyError, TypeError) as exc:
                    agent.current = None
                    answer = local.tr(
                        "Please check the details and try again.",
                        "వివరాలు తనిఖీ చేయండి",
                        "विवरण जाँचें",
                    )
                    if "exceeds" in str(exc):
                        answer = "Payment exceeds total or remaining balance"
                    result = {"error": answer}
                if result:
                    await ws.send_json(result)
                    if remote:
                        remote.history.append(
                            dict(
                                role="user",
                                content="Button/confirmation result: "
                                + json.dumps(result),
                            )
                        )
                await ws.send_json({"assistant": answer, "language": local.lang})
                if remote and answer:
                    try:
                        await ws.send_bytes(await remote.speak(answer))
                    except Exception:
                        await ws.send_json({"synthesize": answer})
                await ws.send_json({"done": True})
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        status = getattr(exc, "status_code", None)
        code = (
            "idle"
            if isinstance(exc, asyncio.TimeoutError)
            else "sarvamKey"
            if status in (401, 403)
            else "quota"
            if status in (402, 429)
            else "sarvamError"
            if cloud
            else "connection"
        )
        with suppress(Exception):
            await ws.send_json({"fatal": code})
    finally:
        with Session.begin() as db:
            db.get(Conversation, sid).ended = now()
        with suppress(Exception):
            await ws.close()
