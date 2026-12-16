"""Collect speech fragments silently. A pause only ends a transcription chunk."""

import re
import unicodedata
from indic_transliteration import sanscript

from .commands import NO, YES, clean

END = re.compile(
    r"(?:^|[\s,.;!?।:—-])(?:st[oāa]p+u?|staapu|over|ovar|finish|that's all|that’s all|స్టాప్|స్టాపు|స్టాప్ చెయ్|ఓవర్|ఓవరు|ఓవర|అంతే|ఆపు|అయిపోయింది|స్టాప్ చేయి|ఆపండి|anthe|aapu|aapandi|स्टॉप|स्टाप|ओवर|बस इतना ही|रुको|बस|बस हो गया|हो गया|bas ho gaya)(?: please| cheyi| karo)?[\s,.!?।:…]*$",
    re.I,
)
START = {"en": "Start talking.", "te": "మాట్లాడటం మొదలుపెట్టండి.", "hi": "बोलना शुरू कीजिए।"}


def romanize(text, speech):
    if speech not in ("tenglish", "hinglish"):
        return text
    script = sanscript.TELUGU if speech == "tenglish" else sanscript.DEVANAGARI
    pattern = (
        r"[\u0c00-\u0c7f]+"
        if speech == "tenglish"
        else r"[\u0900-\u0963\u0966-\u097f]+"
    )

    def word(m):
        latin = sanscript.transliterate(m[0], script, sanscript.ISO)
        latin = latin.replace("ś", "sh").replace("ṣ", "sh").replace("ṭ", "t")
        return "".join(
            c
            for c in unicodedata.normalize("NFD", latin)
            if not unicodedata.combining(c)
        )

    return re.sub(pattern, word, text)


def usable(text, speech):
    """Reject looping output and unrelated scripts before order interpretation."""
    allowed = {
        "auto": "en te hi",
        "te": "en te",
        "hi": "en hi",
        "tenglish": "en te",
        "hinglish": "en hi",
    }.get(speech, "en")
    # Indic syllables contain multiple code points and may loop inside a
    # single word. A UTF-8 replacement character means decoding lost text.
    if "\ufffd" in text or re.search(r"([^\d\s]{1,16})\1{5,}", text):
        return False
    words = text.casefold().split()
    for c in text:
        if c.isalpha():
            script = (
                "te"
                if "\u0c00" <= c <= "\u0c7f"
                else "hi"
                if "\u0900" <= c <= "\u097f"
                else "en"
                if "LATIN" in unicodedata.name(c, "")
                else "other"
            )
            if script not in allowed:
                return False
    for width in range(1, 5):
        for i in range(len(words) - width * 4 + 1):
            group = words[i : i + width]
            if (
                not all(w.isnumeric() for w in group)
                and group * 4 == words[i : i + 4 * width]
            ):
                return False
    return bool(words)


class Dictation:
    def __init__(self):
        self.parts = []

    def accept(self, text, finish=False, confirmation=False):
        text = re.sub("[\u200b-\u200d\ufeff]", "", text).strip()
        end = END.search(text)
        if end:
            while match := END.search(text):
                text = text[: match.start()].strip()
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
