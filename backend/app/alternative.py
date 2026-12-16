import asyncio
import base64
import io
import hashlib
import json
import wave
from contextlib import suppress

import httpx
from fastapi import WebSocketDisconnect
from sarvamai import AsyncSarvamAI

from .commands import NO, YES, clean
from .database import Conversation, Session, now, voice_setting
from .dictation import END, START, Dictation, usable
from .offline import MODEL, recognize
from .realtime import Realtime
from .understand import Intent, Tailor, extraction_prompt, interpret, language

greetings = {}
_rejected_key = None


def sarvam_key():
    key = voice_setting("SARVAM_API_KEY") or ""
    # Never present another provider's credential to the speech service.
    return "" if key.startswith(("gsk_", "AIza", "sk-")) else key


def provider():
    selected = voice_setting("VOICE_PROVIDER") or "browser"
    if selected == "sarvam" and (MODEL / "model.bin").is_file():
        key = sarvam_key()
        if not key:
            return "whisper"
        if hashlib.sha256(key.encode()).digest() == _rejected_key:
            return "whisper"
    return selected


def wav(pcm):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(16000)
        f.writeframes(pcm)
    return buffer.getvalue()


class Sarvam:
    def __init__(self, client, lang, speech="auto"):
        self.client = client
        self.lang = lang + "-IN"
        self.speech = speech or "auto"
        self.detected = None

    async def transcribe(self, pcm):
        code = {"tenglish": "te", "hinglish": "hi"}.get(self.speech, self.speech)
        result = await self.client.speech_to_text.transcribe(
            file=("speech.wav", wav(pcm), "audio/wav"),
            model="saaras:v4",
            language_code="unknown" if code == "auto" else code + "-IN",
            mode="codemix",
        )
        detected = (result.language_code or "").split("-")[0]
        if code != "auto":
            self.detected = code
        elif detected in ("en", "hi", "te") and len(result.transcript.split()) >= 3:
            self.detected = detected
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

    async def extract(self, text, context, lang):
        prompt = (
            extraction_prompt(lang)
            + " Return only valid JSON. Convert Telugu, Hindi and romanized number words to numbers. Preserve explicit names across turns. Remove Telugu dative suffixes (Raviki means Ravi, రవికి means రవి). Keep measurements canonical, e.g. chaathi is chest. Normalize relative delivery dates as today or tomorrow or ISO YYYY-MM-DD. Do not return fields outside this schema: "
            + json.dumps(Intent.model_json_schema(), ensure_ascii=False)
        )
        result = await self.client.chat.completions(
            model="sarvam-105b-conversations",
            temperature=0.1,
            response_format={"type": "json_object"},
            messages=[
                dict(role="system", content=prompt),
                dict(
                    role="user",
                    content=json.dumps(
                        dict(unfinished_order=context, utterance=text),
                        ensure_ascii=False,
                    ),
                ),
            ],
        )
        return Intent.model_validate_json(result.choices[0].message.content)


async def groq_intent(http, key, text, context, lang):
    response = await http.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": "Bearer " + key},
        timeout=8,
        json={
            "model": voice_setting("GROQ_MODEL") or "openai/gpt-oss-20b",
            "reasoning_effort": "low",
            "temperature": 0,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "tailor_intent",
                    "strict": False,
                    "schema": Intent.model_json_schema(),
                },
            },
            "messages": [
                {"role": "system", "content": extraction_prompt(lang)},
                {
                    "role": "user",
                    "content": json.dumps(
                        {"unfinished_order": context, "utterance": text},
                        ensure_ascii=False,
                    ),
                },
            ],
        },
    )
    response.raise_for_status()
    return Intent.model_validate_json(
        response.json()["choices"][0]["message"]["content"]
    )


async def conversation(ws, lang, speech="auto"):
    await ws.accept()
    mode = provider()
    cloud = mode == "sarvam"
    key = sarvam_key()
    available = (MODEL / "model.bin").is_file()
    if cloud and not key and available:
        mode = "whisper"
        await ws.send_json({"fallback": True})
    elif cloud and not key:
        await ws.send_json({"fatal": "sarvamKey"})
        await ws.close()
        return
    with Session.begin() as db:
        row = Conversation(language=lang)
        db.add(row)
        db.flush()
        sid = row.id
    locked = {"tenglish": "te", "hinglish": "hi", "auto": None}.get(speech, speech)
    lang = locked or lang
    local = Tailor(lang, sid)
    local.locked_language = locked
    recording = Dictation()
    stream = None
    pcm = bytearray()
    framed = ws.query_params.get("stream") == "1"
    try:
        async with httpx.AsyncClient(timeout=35) as http:
            remote = (
                Sarvam(
                    AsyncSarvamAI(api_subscription_key=key, httpx_client=http),
                    lang,
                    speech,
                )
                if mode == "sarvam"
                else None
            )
            if remote and framed:
                stream = Realtime(remote, ws)
            agent = local
            groq_key = voice_setting("GROQ_API_KEY") or ""
            if not groq_key.startswith("gsk_"):
                groq_key = None

            async def extract(text, context, language):
                nonlocal groq_key
                if groq_key:
                    try:
                        return await groq_intent(
                            http, groq_key, text, context, language
                        )
                    except (
                        httpx.HTTPError,
                        ValueError,
                        KeyError,
                        IndexError,
                        TypeError,
                    ):
                        groq_key = None
                other = remote.extract if remote else interpret
                return await other(text, context, language)

            async def fallback(exc):
                nonlocal remote, mode
                global _rejected_key
                if not available or getattr(exc, "status_code", None) not in (
                    401,
                    402,
                    403,
                    429,
                ):
                    return False
                if exc.status_code in (401, 403):
                    _rejected_key = hashlib.sha256(key.encode()).digest()
                remote = None
                mode = "whisper"
                local.extractor = extract if groq_key else None
                await ws.send_json({"fallback": True})
                return True

            if remote or groq_key:
                local.extractor = extract
            greeting = START[lang]
            if remote and lang != "en":
                with suppress(Exception):
                    if lang not in greetings:
                        greetings[lang] = await asyncio.wait_for(
                            remote.speak(greeting), 5
                        )
                    await ws.send_bytes(greetings[lang])
                    greeting = None
            await ws.send_json({"ready": True, "greeting": greeting, "language": lang})
            paused = False
            missed = False
            while True:
                msg = await asyncio.wait_for(ws.receive(), 150)
                if msg["type"] == "websocket.disconnect":
                    break
                data = json.loads(msg.get("text") or "{}")
                if data.get("resume"):
                    paused = False
                    continue
                if paused and (
                    data.get("segment")
                    or msg.get("bytes")
                    or "fragment" in data
                    or data.get("finish")
                ):
                    continue
                if framed and msg.get("bytes"):
                    chunk = msg["bytes"]
                    if len(pcm) + len(chunk) > 960000:
                        raise ValueError("Audio frame limit exceeded")
                    pcm.extend(chunk)
                    if stream and not stream.disabled:
                        try:
                            await asyncio.wait_for(stream.feed(chunk), 3)
                        except Exception:
                            await stream.close()
                    continue
                if framed and data.get("segment"):
                    if not pcm:
                        continue
                    msg["bytes"] = bytes(pcm)
                    pcm.clear()
                    if stream and not stream.disabled:
                        try:
                            data["fragment"] = await asyncio.wait_for(
                                stream.finish(), 4
                            )
                            msg.pop("bytes")
                        except Exception:
                            await stream.close()
                    await ws.send_json({"interim": ""})
                if data.get("replace"):
                    agent.current = None
                    local.unfinished = ""
                    local.draft = None
                    recording.parts.clear()
                text = str(data.get("text", data.get("fragment", ""))).strip()[:6000]
                if msg.get("bytes") and remote:
                    try:
                        text = await remote.transcribe(msg["bytes"][:960000])
                    except Exception as exc:
                        if await fallback(exc):
                            pass  # Replay this same PCM frame below.
                        elif getattr(exc, "status_code", None) in (401, 402, 403, 429):
                            raise
                        else:
                            missed = True
                            await ws.send_json({"speechError": "unclear"})
                            continue
                if msg.get("bytes") and mode == "whisper":
                    try:
                        text = await asyncio.to_thread(
                            recognize,
                            wav(msg["bytes"][:960000]),
                            local.lang,
                            speech == "auto",
                        )
                    except Exception:
                        missed = True
                        await ws.send_json({"speechError": "localError", "done": True})
                        continue
                if msg.get("bytes") or data.get("fragment"):
                    if not usable(text, speech):
                        missed = True
                        await ws.send_json({"speechError": "unclear"})
                        continue
                if data.get("text") or data.get("cancel") or data.get("token"):
                    missed = False
                if missed and (data.get("finish") or END.search(text)):
                    # Require review instead of acting on an incomplete turn.
                    if text and END.search(text):
                        prefix = END.sub("", text).strip()
                        if prefix:
                            recording.parts.append(prefix)
                    paused = True
                    missed = False
                    await ws.send_json(
                        {
                            "dictation": recording.transcript,
                            "paused": True,
                            "speechError": "incomplete",
                            "done": True,
                        }
                    )
                    recording.parts.clear()
                    continue
                if data.get("finish") and not recording.parts:
                    paused = True
                    await ws.send_json(
                        {
                            "done": True,
                            "empty": True,
                            "paused": True,
                            "speechError": "unclear",
                        }
                    )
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
                paused = True
                await ws.send_json({"dictation": "", "paused": True})
                if text:
                    local.lang = local.locked_language or language(
                        text, (remote.detected if remote else None) or local.lang
                    )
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
                        else:
                            result, answer = local.decision(token)
                    elif not text:
                        answer = local.tr("Please repeat", "మళ్లీ చెప్పండి", "फिर से कहें")
                    else:
                        try:
                            result, answer = await local.respond(text)
                        except Exception as exc:
                            if not remote or not await fallback(exc):
                                raise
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
                await ws.send_json({"assistant": answer, "language": local.lang})
                if remote and answer:
                    remote.lang = local.lang + "-IN"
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
        if stream:
            await stream.close()
        with Session.begin() as db:
            db.get(Conversation, sid).ended = now()
        with suppress(Exception):
            await ws.close()
