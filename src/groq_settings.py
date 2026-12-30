"""The Groq key of this Windows account, encrypted by Windows (DPAPI) in the user's profile, outside the repository.

Only the same Windows account on the same computer can read the file back. The key is never printed or logged.
"""
import ctypes
import json
import os
from pathlib import Path

FILE = Path.home() / ".maintenance-lab" / "groq.json"
PURPOSE = b"maintenance-lab-groq-v1"  # A blob made for another program is refused.


class Blob(ctypes.Structure):
    _fields_ = [("size", ctypes.c_ulong), ("data", ctypes.POINTER(ctypes.c_char))]


def _windows(name, data):
    if os.name != "nt":
        raise ValueError("L'enregistrement chiffré de la clé demande Windows. Ailleurs, utilisez la variable GROQ_API_KEY.")
    def blob(value):
        return Blob(len(value), ctypes.cast(ctypes.create_string_buffer(value, len(value)), ctypes.POINTER(ctypes.c_char)))
    source, purpose, output = blob(data), blob(PURPOSE), Blob()
    hidden = 1  # CRYPTPROTECT_UI_FORBIDDEN
    if not getattr(ctypes.windll.crypt32, name)(ctypes.byref(source), None, ctypes.byref(purpose), None, None, hidden, ctypes.byref(output)):
        raise ValueError("Windows n'a pas pu lire ou chiffrer la clé Groq. Configurez-la de nouveau.")
    try:
        return ctypes.string_at(output.data, output.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(output.data, ctypes.c_void_p))


def save(key, text, vision, confirmed):
    """`confirmed` is the time when the account owner stated that the plan is free."""
    FILE.parent.mkdir(exist_ok=True)
    content = {"schema": "groq-settings-v1", "text_model": text, "vision_model": vision, "free_plan_confirmed_utc": confirmed,
               "key_dpapi": _windows("CryptProtectData", key.encode()).hex()}
    draft = FILE.with_suffix(".tmp")
    draft.write_text(json.dumps(content, indent=1), encoding="utf-8")
    draft.replace(FILE)


def describe():
    """What is saved, without the key."""
    if not FILE.is_file():
        return None
    try:
        content = json.loads(FILE.read_text(encoding="utf-8"))
        return {name: content[name] for name in ("text_model", "vision_model", "free_plan_confirmed_utc")}
    except (OSError, ValueError, KeyError, TypeError):
        raise ValueError("Le réglage Groq enregistré est illisible. Configurez-le de nouveau.") from None


def environment():
    """The variables of the application server. Empty when nothing is saved."""
    saved = describe()
    if saved is None:
        return {}
    try:
        key = _windows("CryptUnprotectData", bytes.fromhex(json.loads(FILE.read_text(encoding="utf-8"))["key_dpapi"])).decode()
    except (KeyError, TypeError, UnicodeError):
        raise ValueError("Le réglage Groq enregistré est illisible. Configurez-le de nouveau.") from None
    return {"GROQ_API_KEY": key, "GROQ_TEXT_MODEL": saved["text_model"] or "", "GROQ_VISION_MODEL": saved["vision_model"] or "",
            "GROQ_FREE_ACCOUNT_VERIFIED": "1", "GROQ_ALLOW_AGENT": "1", "GROQ_ALLOW_PUBLIC_PDF_EXCERPTS": "1", "GROQ_ALLOW_IMAGE_UPLOADS": "1"}
