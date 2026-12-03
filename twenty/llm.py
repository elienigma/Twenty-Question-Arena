import json
from time import perf_counter
from functools import lru_cache

from langchain.chat_models import init_chat_model
from pydantic import ValidationError
from openai import AuthenticationError, PermissionDeniedError, RateLimitError

from twenty import practice
from twenty.meter import meter
from twenty.settings import is_fake, llm_settings, setting


class PlayerKeyRejected(RuntimeError):
    pass


class BadReply(ValueError):
    pass


@lru_cache
def get_llm():
    provider, model, key, address = llm_settings()
    options = {"timeout": 20}
    if key and provider != "ollama":
        options["google_api_key" if provider == "google_genai" else "api_key"] = key
    if address:
        options["client_options" if provider == "google_genai" else "base_url"] = (
            {"api_endpoint": address} if provider == "google_genai" else address
        )
    if provider == "ollama":
        options = {"client_kwargs": {"timeout": 20}, **({"base_url": address} if address else {})}
    return init_chat_model(model, model_provider=provider, **options)


def ask(system, user):
    if is_fake():
        return practice.reply(system, user)
    model = get_llm()
    started = perf_counter()
    try:
        response = model.invoke([("system", system), ("human", user)])
    except (AuthenticationError, PermissionDeniedError, RateLimitError) as error:
        meter.record(perf_counter() - started, None, None, failed=True)
        if setting("ARENA_PLAYER") == "1":
            raise PlayerKeyRejected from error
        raise
    except Exception:
        meter.record(perf_counter() - started, None, None, failed=True)
        raise
    usage = response.usage_metadata or {}
    meter.record(perf_counter() - started, usage.get("input_tokens"), usage.get("output_tokens"))
    return response.text


def ask_json(system, user, shape, tries=2):
    fields = ", ".join(shape.model_fields)
    prompt = f"{system}\nReply with only a JSON object with the fields {fields}."
    decoder = json.JSONDecoder()
    for _ in range(tries):
        try:
            response = ask(prompt, user)
        except PlayerKeyRejected:
            raise
        except Exception:
            continue
        for index, char in enumerate(response):
            if char == "{":
                try:
                    data, _ = decoder.raw_decode(response[index:])
                    return shape.model_validate(data)
                except (ValidationError, ValueError):
                    continue
    raise BadReply("The host returned no valid reply.")
