import asyncio
import uuid
from datetime import datetime
from temporalio.client import Client

from workflows import OrderWorkflow

ITEMS = ["맥북 프로", "아이폰", "아이패드", "에어팟", "애플워치"]


async def submit_order(client: Client, item: str, index: int):
    order_id = f"ORD-{datetime.now().strftime('%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
    order = {
        "order_id": order_id,
        "item": item,
        "amount": (index + 1) * 100000,
        "address": f"서울시 강남구 {index+1}번지",
    }

    handle = await client.start_workflow(
        OrderWorkflow.run,
        order,
        id=order_id,
        task_queue="order-queue",
    )
    print(f"[{index+1}] 접수: {item} → {order_id}")
    return handle


async def main():
    client = await Client.connect("localhost:7233")

    # 5개 주문을 동시에 제출
    handles = await asyncio.gather(*[
        submit_order(client, item, i)
        for i, item in enumerate(ITEMS)
    ])

    print(f"\n총 {len(handles)}개 주문 접수 완료. Worker 터미널 확인!")


if __name__ == "__main__":
    asyncio.run(main())
