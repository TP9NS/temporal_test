import asyncio
from temporalio.client import Client

from workflows import GreetingWorkflow


async def main():
    client = await Client.connect("localhost:7233")

    result = await client.execute_workflow(
        GreetingWorkflow.run,
        "Temporal",
        id="greeting-workflow-1",
        task_queue="greeting-queue",
    )

    print(f"Workflow result: {result}")


if __name__ == "__main__":
    asyncio.run(main())
