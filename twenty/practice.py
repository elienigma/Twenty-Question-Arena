import json
import re

from twenty.rules import fallback_hint, practice_answer


def reply(system, user):
    secret_id = re.search(r"The secret is (\w+)\.", system).group(1)
    if "one-sentence hint" in system:
        return json.dumps({"hint": fallback_hint(secret_id)})
    return json.dumps({"answer": practice_answer(secret_id, user)})
