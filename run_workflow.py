import asyncio
import uuid
from datetime import datetime
from temporalio.client import Client

from workflows import OrderWorkflow


async def main():
    client = await Client.connect("localhost:7233")

    order_id = f"ORD-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
    order = {
        "order_id": order_id,
        "item": "맥북 프로",
        "amount": 3500000,
        "address": "서울시 강남구 테헤란로 123",
    }

    # start_workflow: 결과를 기다리지 않고 바로 리턴 (비동기)
    handle = await client.start_workflow(
        OrderWorkflow.run,
        order,
        id=order["order_id"],
        task_queue="order-queue",
    )

    print(f"주문 접수 완료!")
    print(f"워크플로우 ID: {handle.id}")
    print(f"상태 확인: python check_status.py {handle.id}")


if __name__ == "__main__":
    asyncio.run(main())
