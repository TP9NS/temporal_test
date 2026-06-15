import asyncio
from temporalio.client import Client
from temporalio.worker import Worker

from workflows import OrderWorkflow
from activities import check_stock, process_payment, request_shipment, send_confirmation


async def main():
    client = await Client.connect("localhost:7233")

    worker = Worker(
        client,
        task_queue="order-queue",
        workflows=[OrderWorkflow],
        activities=[check_stock, process_payment, request_shipment, send_confirmation],
        max_concurrent_activities=10,    # 동시에 처리할 Activity 수
        max_concurrent_workflow_tasks=5, # 동시에 처리할 Workflow 수
    )

    print("Worker 시작. 주문 대기 중...")
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
