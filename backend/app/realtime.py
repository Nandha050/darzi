"""One manual-endpointed Saaras connection per assistant session."""

import asyncio
import base64
import json
from contextlib import AsyncExitStack, suppress

from sarvamai.types.realtime_audio_input import RealtimeAudioInput
from sarvamai.types.realtime_speech_start import RealtimeSpeechStart
from sarvamai.types.realtime_speech_end import RealtimeSpeechEnd

from .dictation import usable


class Realtime:
    def __init__(self, remote, ws):
        self.remote = remote
        self.ws = ws
        self.stack = AsyncExitStack()
        self.socket = self.reader = None
        self.disabled = False

    async def receive(self):
        while True:
            event = await self.socket.recv()
            if event.event == "transcript.partial":
                if usable(event.text, self.remote.speech):
                    await self.ws.send_json({"interim": event.text})
            elif event.event == "transcript.final":
                if not usable(event.text, self.remote.speech):
                    raise ValueError("Unusable final transcript")
                language = (event.language or "").split("-")[0]
                if language in ("te", "hi", "en"):
                    self.remote.detected = language
                return event.text.strip()
            elif event.event in ("error", "session.end"):
                raise RuntimeError("Speech stream ended")

    async def feed(self, pcm):
        if self.socket is None:
            speech = self.remote.speech
            code = {"tenglish": "te", "hinglish": "hi"}.get(speech, speech)
            connection = self.remote.client.speech_to_text_realtime_streaming.connect(
                model="saaras:v4",
                mode="codemix",
                stream_type="fast",
                language_code="auto" if code == "auto" else code + "-IN",
                endpointing="manual",
                encoding="linear16",
                sample_rate="16000",
                keyterms=json.dumps(
                    [
                        "measurements",
                        "chest",
                        "shoulder",
                        "sleeve",
                        "advance",
                        "delivery",
                        "balance",
                        "kurta",
                        "blouse",
                    ]
                ),
            )
            self.socket = await self.stack.enter_async_context(connection)
        if self.reader is None:
            await self.socket.send_realtime_speech_start(RealtimeSpeechStart())
            self.reader = asyncio.create_task(self.receive())
        await self.socket.send_realtime_audio_input(
            RealtimeAudioInput(audio=base64.b64encode(pcm).decode("ascii"))
        )

    async def finish(self):
        await self.socket.send_realtime_speech_end(RealtimeSpeechEnd())
        text = await self.reader
        self.reader = None
        return text

    async def close(self):
        self.disabled = True
        if self.reader:
            self.reader.cancel()
            with suppress(Exception, asyncio.CancelledError):
                await self.reader
        with suppress(Exception):
            await asyncio.wait_for(self.stack.aclose(), 1)
