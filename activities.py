import asyncio
import random
from temporalio import activity


@activity.defn
async def check_stock(item: str) -> dict:
    print(f"재고 확인 중: {item}")
    await asyncio.sleep(1)

    stock = random.randint(0, 5)
    if stock == 0:
        raise Exception(f"재고 없음: {item}")

    return {"item": item, "stock": stock}


@activity.defn
async def process_payment(order_id: str, amount: int) -> dict:
    print(f"결제 처리 중: {order_id}, {amount}원")
    await asyncio.sleep(2)

    # 20% 확률로 결제 실패 (Temporal 재시도 확인용)
    if random.random() < 0.9:
        raise Exception("결제 서버 일시 오류 — 재시도 필요")

    return {"order_id": order_id, "amount": amount, "status": "paid"}


@activity.defn
async def request_shipment(order_id: str, address: str) -> dict:
    print(f"출고 요청: {order_id} → {address}")
    await asyncio.sleep(1.5)

    tracking_number = f"TRK-{random.randint(100000, 999999)}"
    return {"tracking_number": tracking_number, "address": address}


@activity.defn
async def send_confirmation(order_id: str, tracking_number: str) -> str:
    print(f"주문 확인 이메일 발송: {order_id}")
    await asyncio.sleep(0.5)

    return f"[{order_id}] 주문 완료! 운송장 번호: {tracking_number}"
