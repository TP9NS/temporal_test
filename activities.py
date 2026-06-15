from temporalio import activity


@activity.defn
async def say_hello(name: str) -> str:
    print(f"[Activity] say_hello called with: {name}")
    return f"Hello, {name}!"


@activity.defn
async def say_goodbye(name: str) -> str:
    print(f"[Activity] say_goodbye called with: {name}")
    return f"Goodbye, {name}!"
