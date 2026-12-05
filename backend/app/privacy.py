"""Privacy helpers: best-effort PII redaction and salted client-id hashing."""
import hashlib
import os
import re
import unicodedata

URL = re.compile(r"https?://\S+|www\.\S+", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
HANDLE = re.compile(r"(?<![\w@])@[A-Za-z0-9_.]{3,}")             # @username style social handles
PHONE = re.compile(r"(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)")
LONGNUM = re.compile(r"\b\d{6,}\b")
CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
# Invisible / direction-override characters: they can disguise text (e.g. U+202E reverses what the reader sees)
# and let "te\u200bst@mail.com" slip past the e-mail pattern.
INVISIBLE = re.compile("[\u200b\u202a-\u202e\u2066-\u2069\ufeff]")


def redact(text: str) -> str:
    # NFKC folds look-alike forms (full-width digits/letters, non-breaking hyphen, Arabic presentation forms)
    # so the patterns below cannot be dodged with them.
    t = unicodedata.normalize("NFKC", text or "")
    t = INVISIBLE.sub("", CTRL.sub("", t))
    t = URL.sub("[link removed]", t)
    t = EMAIL.sub("[email removed]", t)
    t = HANDLE.sub("[handle removed]", t)
    t = PHONE.sub("[phone removed]", t)
    t = LONGNUM.sub("[number removed]", t)
    return re.sub(r"[ \t]+", " ", t).strip()


def salt() -> str:
    return os.environ.get("UNISIGNAL_SALT", "dev-salt-change-me")


def hash_client(client_id: str, s: str | None = None) -> str:
    return hashlib.sha256(f"{s or salt()}:{client_id}".encode()).hexdigest()[:32]
