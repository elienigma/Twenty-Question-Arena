import json
import os
from tempfile import NamedTemporaryFile

from dotenv import load_dotenv

from twenty.paths import ROOT, data_dir

load_dotenv(ROOT / ".env")


def saved_settings():
    path = data_dir() / "settings.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def save_settings(values):
    folder = data_dir()
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as handle:
        name = handle.name
        try:
            json.dump(values, handle)
            handle.close()
            os.replace(name, folder / "settings.json")
        finally:
            if os.path.exists(name):
                os.unlink(name)


def setting(name, default=""):
    return (os.getenv(name) or saved_settings().get(name) or default).strip()


def llm_settings():
    provider = setting("LLM_PROVIDER", "fake").lower()
    key = setting("LLM_API_KEY")
    if provider == "openai" and not key:
        key = setting("OPENAI_API_KEY")
    return provider, setting("LLM_MODEL", "fake"), key, setting("LLM_BASE_URL")


def is_fake():
    return llm_settings()[0] == "fake"


def clean_text(text):
    return " ".join(text.split())
