import hashlib
import hmac
import re
import secrets
import smtplib
import ssl
import time
from email.message import EmailMessage
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from openai import OpenAI
from pydantic import BaseModel, Field

from twenty import settings

router = APIRouter(prefix="/api/setup")
SIGNING_KEY = secrets.token_bytes(32)
EMAIL = re.compile(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+")
SMTP_HOSTS = {
    "gmail.com": ("smtp.gmail.com", 465, "ssl"),
    "outlook.com": ("smtp-mail.outlook.com", 587, "starttls"),
    "hotmail.com": ("smtp-mail.outlook.com", 587, "starttls"),
    "yahoo.com": ("smtp.mail.yahoo.com", 465, "ssl"),
}


class KeyInput(BaseModel):
    key: str = Field(default="", max_length=512, repr=False)
    model: str = Field(default="gpt-4o-mini", min_length=1, max_length=100)


class MailInput(BaseModel):
    address: str = Field(default="", max_length=254)
    password: str = Field(default="", max_length=256, repr=False)
    host: str = Field(default="", max_length=253)
    port: int = Field(default=587, ge=1, le=65535)
    security: Literal["ssl", "starttls"] = "starttls"


class SetupSave(KeyInput):
    ticket: str = Field(max_length=200, repr=False)
    mail: MailInput | None = None
    skip_email: bool = False


def require_local(request: Request):
    if request.client is None or request.client.host not in {"127.0.0.1", "::1"}:
        raise HTTPException(403, "Setup is available on this computer only.")


def needs_setup():
    return settings.setting("ARENA_PLAYER") == "1" and not settings.llm_settings()[2]


def configured_mail():
    stored = settings.saved_settings()
    names = ("ARENA_MAIL_ADDRESS", "ARENA_MAIL_PASSWORD", "ARENA_MAIL_HOST", "ARENA_MAIL_PORT", "ARENA_MAIL_SECURITY")
    values = dict(zip(("address", "password", "host", "port", "security"),
                      (settings.setting(name) for name in names)))
    if all(values.values()):
        return values
    return stored.get("mail")


def prepare_mail(mail):
    if not EMAIL.fullmatch(mail.address) or not mail.password:
        raise HTTPException(422, "Enter an email address and its app password.")
    domain = mail.address.rsplit("@", 1)[1].lower()
    host, port, security = (mail.host, mail.port, mail.security) if mail.host else SMTP_HOSTS.get(domain, ("", 0, ""))
    if not host or not re.fullmatch(r"[A-Za-z0-9.-]+", host):
        raise HTTPException(422, "Enter the SMTP server and port for this provider.")
    return {"address": mail.address, "password": mail.password, "host": host, "port": port, "security": security}


def deliver(mail, recipient, subject, body):
    message = EmailMessage()
    message["From"] = mail["address"]
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    context = ssl.create_default_context()
    port = int(mail["port"])
    if mail["security"] == "ssl":
        with smtplib.SMTP_SSL(mail["host"], port, timeout=10, context=context) as server:
            server.login(mail["address"], mail["password"])
            server.send_message(message)
    else:
        with smtplib.SMTP(mail["host"], port, timeout=10) as server:
            server.starttls(context=context)
            server.login(mail["address"], mail["password"])
            server.send_message(message)


def signature(expires, key, model):
    return hmac.new(SIGNING_KEY, f"{expires}\n{model}\n{key}".encode(), hashlib.sha256).hexdigest()


@router.get("/status")
def status(request: Request):
    require_local(request)
    provider, model, key, _ = settings.llm_settings()
    return {"required": needs_setup(), "has_key": bool(key), "last_four": key[-4:] if len(key) >= 4 else "",
            "model": model if provider == "openai" and model != "fake" else "gpt-4o-mini",
            "email_enabled": bool(configured_mail())}


@router.post("/test-key")
def test_key(data: KeyInput, request: Request):
    require_local(request)
    key = data.key.strip() or settings.llm_settings()[2]
    if not key:
        raise HTTPException(400, "Enter your OpenAI API key.")
    try:
        with OpenAI(api_key=key, base_url="https://api.openai.com/v1", timeout=12, max_retries=0) as client:
            client.responses.create(model=data.model, input="Reply OK.", max_output_tokens=16)
    except Exception:
        raise HTTPException(400, "OpenAI could not validate the key and model. Check access and billing.") from None
    expires = int(time.time()) + 600
    return {"ticket": f"{expires}.{signature(expires, key, data.model)}"}


@router.post("/test-email")
def test_email(data: MailInput, request: Request):
    require_local(request)
    mail = prepare_mail(data)
    try:
        deliver(mail, mail["address"], "Arena email test", "Password-reset email is ready to use.")
    except (OSError, smtplib.SMTPException):
        raise HTTPException(400, "Email test failed. Check the SMTP settings and app password.") from None
    return {"ok": True}


@router.post("/save")
def save(data: SetupSave, request: Request):
    require_local(request)
    key = data.key.strip() or settings.llm_settings()[2]
    try:
        stamp, proof = data.ticket.split(".", 1)
        expires = int(stamp)
    except ValueError:
        raise HTTPException(400, "Test your key first.") from None
    if not key or expires < time.time() or not hmac.compare_digest(proof, signature(expires, key, data.model)):
        raise HTTPException(400, "Test your key again before saving.")
    previous = settings.saved_settings()
    mail = None if data.skip_email else prepare_mail(data.mail) if data.mail else previous.get("mail")
    settings.save_settings({"LLM_PROVIDER": "openai", "LLM_MODEL": data.model, "OPENAI_API_KEY": key, "mail": mail})
    from twenty.llm import get_llm
    get_llm.cache_clear()
    return {"ok": True}
