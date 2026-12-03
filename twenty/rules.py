import re
import secrets

from twenty.settings import clean_text

MAX_QUESTIONS = 20
HINT_AFTER = 10
MAX_LINE = 200

SECRETS = [
    {"id": name, "name": name, "aliases": aliases, "category": category, "facts": facts}
    for name, aliases, category, facts in [
        ("elephant", ["elephants"], "animal", [
            "It has a trunk.", "It is very large.", "It has four legs.",
            "It eats plants.", "It has large ears.", "It can have tusks.",
        ]),
        ("penguin", ["penguins"], "animal", [
            "It swims with flippers.", "It is a bird.", "It has feathers.",
            "It eats fish.", "It lays eggs.", "It waddles on land.",
        ]),
        ("pizza", ["pizzas"], "food", [
            "It is often cut into triangular slices.", "It is baked.",
            "It has a dough base.", "It often has cheese.", "It can have tomato sauce.",
            "It is often round.",
        ]),
        ("banana", ["bananas"], "food", [
            "It has a peel.", "It is a fruit.", "It is usually yellow when ripe.",
            "It is curved.", "It grows in bunches.", "It tastes sweet.",
        ]),
        ("bicycle", ["bicycles", "bike", "bikes"], "object", [
            "It has two wheels.", "It has pedals.", "It has handlebars.",
            "A person can ride it.", "It has a saddle.", "It can have a chain.",
        ]),
        ("guitar", ["guitars"], "object", [
            "It usually has six strings.", "It is a musical instrument.",
            "It can be acoustic or electric.", "It has a neck.", "It can be strummed.",
            "It usually has frets.",
        ]),
        ("umbrella", ["umbrellas"], "object", [
            "It helps keep rain off you.", "It has a handle.", "It can fold.",
            "It can provide shade.", "It has a fabric canopy.", "It opens above your head.",
        ]),
        ("pyramid", ["pyramids"], "place", [
            "It has triangular sides.", "The sides meet at a point.",
            "Famous examples are in Egypt.", "It can have a square base.",
            "Ancient examples are made of stone.", "Some were built as tombs.",
        ]),
        ("moon", ["moons", "luna"], "place", [
            "It orbits Earth.", "It is a natural satellite.", "It reflects sunlight.",
            "It has craters.", "It has phases.", "Astronauts have walked on it.",
        ]),
        ("telescope", ["telescopes"], "object", [
            "It helps you see distant objects.", "Astronomers use it.",
            "Some versions use mirrors.", "Some versions use lenses.",
            "It can be mounted on a tripod.", "It can be used to observe planets.",
        ]),
    ]
]
SECRET_BY_ID = {item["id"]: item for item in SECRETS}
CATEGORIES = {item["category"] for item in SECRETS}
SECRET_NAMES = {name for item in SECRETS for name in (item["name"], *item["aliases"])}
STOP_WORDS = set("a an the is it its does do have has can be of on in to what with are very".split())

class BadMove(ValueError):
    pass

def pick_secret():
    return secrets.choice(SECRETS)

def clean_line(text):
    cleaned = clean_text(text)
    if not 2 <= len(text) <= MAX_LINE or not 2 <= len(cleaned) <= MAX_LINE:
        raise BadMove("Enter 2 to 200 characters.")
    return cleaned

def normal(text):
    cleaned = clean_text(text).casefold().strip(" .!?,;:")
    return re.sub(r"^(a|an|the)\s+", "", cleaned)

def is_correct(secret_id, guess):
    secret = SECRET_BY_ID[secret_id]
    return normal(guess) in [secret["name"], *secret["aliases"]]

def mentions_secret(secret_id, text):
    secret = SECRET_BY_ID[secret_id]
    names = "|".join(map(re.escape, [secret["name"], *secret["aliases"]]))
    return bool(re.search(rf"\b(?:{names})\b", text, re.IGNORECASE))

def fallback_hint(secret_id):
    return next(fact for fact in SECRET_BY_ID[secret_id]["facts"]
                if not mentions_secret(secret_id, fact))

def identity_answer(secret_id, question):
    text = clean_text(question).casefold().strip(" .!?,;:")
    text = re.sub(r"^is (?:it|this|that|the secret)\s+", "", text)
    target = normal(text)
    if target in CATEGORIES:
        return "yes" if target == SECRET_BY_ID[secret_id]["category"] else "no"
    if target in SECRET_NAMES:
        return "yes" if is_correct(secret_id, target) else "no"
    return None

def practice_answer(secret_id, question):
    answer = identity_answer(secret_id, question)
    if answer is not None:
        return answer
    words = set(re.findall(r"\b\w+\b", question.casefold())) - STOP_WORDS
    facts = " ".join(SECRET_BY_ID[secret_id]["facts"])
    return "yes" if words.intersection(re.findall(r"\b\w+\b", facts.casefold())) else "no"
