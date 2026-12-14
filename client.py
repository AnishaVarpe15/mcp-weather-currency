import asyncio

from agent import ask, build_agent


async def main():
    agent, tools = await build_agent()
    print(f"Available Tools : {len(tools)}")
    for tool in tools:
        print("-", tool.name)

    print("\nAsk your question (type 'exit' to quit).")
    history = []

    while True:
        try:
            question = (await asyncio.to_thread(input, "\nYou: ")).strip()
        except EOFError:
            break

        if question.lower() in ("exit", "quit"):
            break
        if not question:
            continue

        try:
            result = await ask(agent, question, history)
        except Exception as e:
            print(f"\nError: {e}")
            continue

        print()
        for name, content in result["tool_results"]:
            print(f"[live data from tool '{name}'] {content}")
        print("\nAgent:", result["answer"])

        history.append({"role": "user", "content": question})
        history.append({"role": "assistant", "content": result["answer"]})


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nBye!")