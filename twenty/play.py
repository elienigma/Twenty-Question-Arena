from twenty.game import Store
from twenty.rules import BadMove


def parse(line):
    first, _, rest = line.strip().partition(" ")
    if first.casefold() == "hint" and not rest:
        return {"action": "hint"}
    if first.casefold() == "guess":
        return {"action": "guess", "text": rest}
    return {"action": "ask", "text": line}


def main():
    store = Store()
    try:
        while True:
            game_id = store.create()
            view = store.view(game_id)
            print(f"Category: {view['category']}. Ask a question, type guess <thing>, or type hint.")
            while view["status"] == "playing":
                before = len(view["history"])
                try:
                    line = input(f"({view['used']}/{view['max']} used) > ")
                    view = store.play(game_id, parse(line))
                except BadMove as error:
                    print(error)
                    continue
                for entry in view["history"][before:]:
                    print(entry["reply"])
            result = "You won!" if view["status"] == "won" else "You lost."
            print(f"{result} The secret was {view['answer']}.")
            if input("Play again? [y/N] ").strip().casefold() not in {"y", "yes"}:
                break
    except (KeyboardInterrupt, EOFError):
        print("\nGoodbye!")


if __name__ == "__main__":
    main()
