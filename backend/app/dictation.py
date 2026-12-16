"""Collect speech fragments silently. A pause only ends a transcription chunk."""

import re

from .commands import NO, YES, clean

END = re.compile(
    r"(?:^|[\s,.;!?।])(?:stop|over|that's all|that’s all|స్టాప్|స్టాపు|ఓవర్|అంతే|ఆపు|అయిపోయింది|స్టాప్ చేయి|ఆపండి|anthe|aapu|స్టాప్‌|स्टॉप|ओवर|बस इतना ही|रुको|बस|बस हो गया|हो गया|bas ho gaya)[\s,.!?।]*$",
    re.I,
)
START = {"en": "Start talking.", "te": "మాట్లాడటం మొదలుపెట్టండి.", "hi": "बोलना शुरू कीजिए।"}


class Dictation:
    def __init__(self):
        self.parts = []

    def accept(self, text, finish=False, confirmation=False):
        text = text.strip()
        end = END.search(text)
        if end:
            text = text[: end.start()].strip()
        if confirmation and not self.parts and clean(text) in YES | NO:
            finish = True
        if text:
            self.parts.append(text)
        if not finish and not end:
            return None
        result = " ".join(self.parts)
        self.parts.clear()
        return result

    @property
    def transcript(self):
        return " ".join(self.parts)
