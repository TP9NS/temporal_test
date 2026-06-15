import asyncio
from temporalio.client import Client
from temporalio.worker import Worker

from workflows import GreetingWorkflow
from activities import say_hello, say_goodbye


async def main():
    client = await Client.connect("localhost:7233")

    worker = Worker(
        client,
        task_queue="greeting-queue",
        workflows=[GreetingWorkflow],
        activities=[say_hello, say_goodbye],
    )

    print("Worker started. Listening on task_queue='greeting-queue'...")
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
