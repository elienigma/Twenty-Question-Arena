import argparse
import csv
import math
import statistics
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from twenty import rules
from twenty.llm import get_llm
from twenty.game import Store
from twenty.meter import Call, meter
from twenty.settings import llm_settings, setting

ROOT = Path(__file__).resolve().parent.parent

QUESTIONS = [
    "Is it alive?",
    "Is it bigger than a person?",
    "Can you hold it in one hand?",
    "Is it made by people?",
    "Can you eat it?",
    "Is it found indoors?",
    "Does it have legs?",
    "Is it used for fun?",
    "Is it older than 100 years?",
    "Is it found in many countries?",
    "Is it heavier than a bicycle?",
    "Is it usually one colour?",
    "Does it make a sound?",
    "Can it move by itself?",
    "Is it found in nature?",
    "Is it something you can buy?",
    "Is it round?",
    "Does it need electricity?",
]
BEFORE_HINT = rules.HINT_AFTER


@dataclass
class Move:
    action: str
    seconds: float
    calls: list[Call]


@dataclass
class Run:
    secret: str
    status: str
    moves: list[Move]

    @property
    def calls(self) -> list[Call]:
        return [call for move in self.moves for call in move.calls]

    @property
    def seconds(self) -> float:
        return sum(move.seconds for move in self.moves)


def script(secret_name: str) -> list[dict]:
    asks = [{"action": "ask", "text": text} for text in QUESTIONS]
    return asks[:BEFORE_HINT] + [{"action": "hint"}] + asks[BEFORE_HINT:] + [{"action": "guess", "text": secret_name}]


def play_game(store: Store, secret_id: str) -> Run:
    game_id = store.create(secret_id)
    moves = []
    view: dict = {}
    for turn in script(rules.SECRET_BY_ID[secret_id]["name"]):
        first = len(meter.calls)
        started = time.perf_counter()
        view = store.play(game_id, turn)
        moves.append(Move(turn["action"], time.perf_counter() - started, meter.calls[first:]))
    return Run(secret_id, view["status"], moves)


def prices() -> dict | None:
    raw = [setting("OPENAI_PRICE_INPUT_PER_M"), setting("OPENAI_PRICE_OUTPUT_PER_M")]
    if not any(raw):
        return None
    try:
        values = [float(value) for value in raw]
    except ValueError:
        raise RuntimeError("Set both pricing variables to numbers or leave both blank.") from None
    if any(not math.isfinite(value) or value < 0 for value in values):
        raise RuntimeError("Token prices must be finite and nonnegative.")
    return dict(zip(("input", "output"), values))


def token_total(calls: list[Call], field: str) -> int | None:
    values = [getattr(call, field) for call in calls]
    return None if None in values else sum(values)


def cost(calls: list[Call], price: dict | None) -> float | None:
    input_tokens = token_total(calls, "input_tokens")
    output_tokens = token_total(calls, "output_tokens")
    if price is None or input_tokens is None or output_tokens is None:
        return None
    return (input_tokens * price["input"] + output_tokens * price["output"]) / 1_000_000


def percentile(values: list[float], share: int) -> float:
    ordered = sorted(values)
    return ordered[max(math.ceil(share / 100 * len(ordered)), 1) - 1]


def spread(values: list[float]) -> dict:
    if not values:
        return None
    return {"average": statistics.mean(values), "p50": percentile(values, 50),
            "p95": percentile(values, 95), "max": max(values)}


def summarize(runs: list[Run], price: dict | None) -> dict:
    calls = [call for run in runs for call in run.calls]
    model_moves = [move for run in runs for move in run.moves if move.calls]
    costs = [cost(run.calls, price) for run in runs]
    costs_available = all(value is not None for value in costs)
    input_tokens = token_total(calls, "input_tokens")
    output_tokens = token_total(calls, "output_tokens")
    return {
        "games": len(runs),
        "won": sum(run.status == "won" for run in runs),
        "game_seconds": spread([run.seconds for run in runs]),
        "move_seconds": spread([move.seconds for move in model_moves]),
        "call_seconds": spread([call.seconds for call in calls]),
        "calls_per_game": statistics.mean(len(run.calls) for run in runs),
        "retries": sum(max(len(move.calls) - 1, 0) for move in model_moves),
        "failed_calls": sum(call.failed for call in calls),
        "input_tokens": None if input_tokens is None else input_tokens / len(runs),
        "output_tokens": None if output_tokens is None else output_tokens / len(runs),
        "game_cost": spread(costs) if costs_available else None,
        "total_cost": sum(costs) if costs_available else None,
    }


def money(value: float | None) -> str:
    return "n/a" if value is None else f"${value:.5f}"


def token_text(value):
    return "n/a" if value is None else f"{value:.0f}"


def render(summary: dict, price: dict | None, model: str, provider: str) -> str:
    rows = [("Game (20 moves)", "game_seconds"), ("Model move", "move_seconds"), ("Model call", "call_seconds")]
    lines = [
        "# Twenty Questions: cost and speed report",
        "",
        f"Model: {model}. Games played: {summary['games']} ({summary['won']} won). "
        "Each game is a fixed script: 18 questions, 1 hint and a final correct guess (20 moves).",
        "",
        "## Latency (seconds)",
        "",
        "| What | Average | Median | 95th percentile | Slowest |",
        "|---|---|---|---|---|",
    ]
    for label, key in rows:
        item = summary[key]
        if item is None:
            lines.append(f"| {label} | n/a | n/a | n/a | n/a |")
            continue
        lines.append(f"| {label} | {item['average']:.2f} | {item['p50']:.2f} | {item['p95']:.2f} | {item['max']:.2f} |")
    lines += [
        "",
        "## Tokens and calls (average per game)",
        "",
        f"- Model calls: {summary['calls_per_game']:.1f}",
        f"- Input tokens: {token_text(summary['input_tokens'])}",
        f"- Output tokens: {token_text(summary['output_tokens'])}",
        f"- Extra attempts across model moves (all games): {summary['retries']}",
        "",
        f"- Failed model calls: {summary['failed_calls']}",
        "",
        "## Estimated cost (USD)",
        "",
    ]
    if provider == "fake":
        lines.append("Practice mode made zero model calls. Estimated model cost: $0.00.")
    elif provider != "openai":
        lines.append("The pricing settings in this report apply to OpenAI only.")
    elif price is None:
        lines.append("Cost not calculated: set OPENAI_PRICE_INPUT_PER_M and OPENAI_PRICE_OUTPUT_PER_M in .env "
                     "(dollars per million tokens, from OpenAI's pricing page).")
    elif summary["game_cost"] is None:
        lines.append("Cost unavailable because at least one call did not return token counts.")
    else:
        item = summary["game_cost"]
        lines += [
            f"Prices used: ${price['input']} per million input tokens, ${price['output']} per million output tokens.",
            "",
            "| What | Average | Median | 95th percentile | Most expensive |",
            "|---|---|---|---|---|",
            f"| One game | {money(item['average'])} | {money(item['p50'])} | {money(item['p95'])} | {money(item['max'])} |",
            "",
            f"Total for {summary['games']} games: {money(summary['total_cost'])}",
        ]
    return "\n".join(lines) + "\n"


def write_csv(path, runs: list[Run], price: dict | None) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["game", "secret", "status", "moves", "calls", "input_tokens", "output_tokens",
                         "seconds", "cost_usd"])
        for number, run in enumerate(runs, 1):
            calls = run.calls
            spent = cost(calls, price)
            writer.writerow([number, run.secret, run.status, len(run.moves), len(calls),
                             token_total(calls, "input_tokens"), token_total(calls, "output_tokens"),
                             f"{run.seconds:.2f}", "" if spent is None else f"{spent:.6f}"])


def runs_arg(text: str) -> int:
    value = int(text)
    if not 1 <= value <= 100:
        raise argparse.ArgumentTypeError("--runs must be from 1 to 100")
    return value


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python report.py")
    parser.add_argument("--runs", type=runs_arg, default=20)
    parser.add_argument("--yes", action="store_true")
    options = parser.parse_args(argv)
    provider, model, key, _ = llm_settings()
    if provider == "openai" and not key:
        parser.error("Set OPENAI_API_KEY or LLM_API_KEY before running the OpenAI benchmark.")
    price = prices() if provider == "openai" else None
    if provider == "fake":
        print(f"Practice benchmark: {options.runs} games, zero model calls.")
    else:
        print(f"This runs {options.runs} games with {model}. Up to {options.runs * 38} model invocations "
              "may be attempted by the game. Provider retries can add requests.")
        if not options.yes and input("Continue? (y/n) ").strip().lower() != "y":
            return
    if provider != "fake":
        get_llm()
    store = Store()
    runs: list[Run] = []
    meter.calls.clear()
    meter.enabled = True
    try:
        for number in range(1, options.runs + 1):
            secret_id = rules.SECRETS[(number - 1) % len(rules.SECRETS)]["id"]
            run = play_game(store, secret_id)
            runs.append(run)
            print(f"Game {number}/{options.runs} ({secret_id}): {run.status}, "
                  f"{len(run.calls)} calls, {run.seconds:.1f}s")
    finally:
        meter.enabled = False
        meter.calls.clear()
    if not runs:
        return
    text = render(summarize(runs, price), price, model, provider)
    folder = ROOT / "reports"
    folder.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    (folder / f"cost_report_{stamp}.md").write_text(text, encoding="utf-8", newline="\n")
    write_csv(folder / f"cost_report_{stamp}.csv", runs, price)
    print("\n" + text)
    print(f"Saved in {folder}")


def run() -> None:
    try:
        main()
    except RuntimeError as error:
        print(error)
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")


if __name__ == "__main__":
    run()
