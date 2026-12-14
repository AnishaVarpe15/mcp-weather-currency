import asyncio
import json
import os
from datetime import date
from pathlib import Path

from agent import DEFAULT_MODEL, ask, build_agent

BASE_DIR = Path(__file__).parent
QUESTIONS_FILE = BASE_DIR / "evals" / "questions.json"
RESULTS_FILE = BASE_DIR / "evals" / "results.md"
PAUSE_SECONDS = 3  # stay under the free-tier rate limit


def is_correct(expected, called):
    """Pass if every expected tool was called.

    If no tool is expected, pass only when no tool was called.
    """
    if not expected:
        return len(called) == 0
    return set(expected).issubset(set(called))


def _names(tools):
    return ", ".join(tools) if tools else "none"


def write_report(results, model):
    passed = sum(1 for r in results if r["ok"])
    total = len(results)
    lines = [
        "# Tool-selection evaluation",
        "",
        f"- Date: {date.today().isoformat()}",
        f"- Model: {model}",
        f"- Result: {passed}/{total} correct ({100 * passed / total:.1f}%)",
        "",
        "A question passes when the agent called every expected tool (and no "
        "tool at all for questions that need none).",
        "",
        "| # | Question | Expected tools | Called tools | Result |",
        "|---|---|---|---|---|",
    ]
    for i, r in enumerate(results, 1):
        status = "PASS" if r["ok"] else "FAIL"
        lines.append(
            f"| {i} | {r['question']} | {_names(r['expected'])} "
            f"| {_names(r['called'])} | {status} |"
        )
    RESULTS_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return passed, total


async def main():
    cases = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    agent, _ = await build_agent()

    results = []
    for number, case in enumerate(cases, 1):
        error = ""
        try:
            result = await ask(agent, case["question"])
            called = sorted(set(result["tool_names"]))
        except Exception as e:
            called, error = [], str(e)

        ok = not error and is_correct(case["expected_tools"], called)
        results.append(
            {
                "question": case["question"],
                "expected": case["expected_tools"],
                "called": called,
                "ok": ok,
            }
        )
        print(f"[{number}/{len(cases)}] {'PASS' if ok else 'FAIL'}: {case['question']}")
        print(f"    expected={case['expected_tools']} called={called} {error}")
        await asyncio.sleep(PAUSE_SECONDS)

    model = os.getenv("GROQ_MODEL", DEFAULT_MODEL)
    passed, total = write_report(results, model)
    print(f"\nAccuracy: {passed}/{total} ({100 * passed / total:.1f}%)")
    print(f"Report written to {RESULTS_FILE}")


if __name__ == "__main__":
    asyncio.run(main())