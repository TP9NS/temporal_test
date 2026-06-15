from datetime import timedelta
from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from activities import check_stock, process_payment, request_shipment, send_confirmation


@workflow.defn
class OrderWorkflow:
    @workflow.run
    async def run(self, order: dict) -> dict:
        # 1. 재고 확인
        stock_info = await workflow.execute_activity(
            check_stock,
            order["item"],
            start_to_close_timeout=timedelta(seconds=10),
        )

        # 2. 결제 처리 (실패 시 최대 5회 재시도)
        payment = await workflow.execute_activity(
            process_payment,
            args=[order["order_id"], order["amount"]],
            start_to_close_timeout=timedelta(seconds=10),
            retry_policy=RetryPolicy(maximum_attempts=5),
        )

        # 3. 출고 요청 (재고 확인된 아이템 + 결제 완료된 주문 ID 사용)
        shipment = await workflow.execute_activity(
            request_shipment,
            args=[payment["order_id"], order["address"]],
            start_to_close_timeout=timedelta(seconds=10),
        )

        # 4. 확인 이메일 발송
        message = await workflow.execute_activity(
            send_confirmation,
            args=[order["order_id"], shipment["tracking_number"]],
            start_to_close_timeout=timedelta(seconds=10),
        )

        return {
            "order_id": order["order_id"],
            "item": stock_info["item"],
            "remaining_stock": stock_info["stock"] - 1,
            "amount": payment["amount"],
            "tracking_number": shipment["tracking_number"],
            "message": message,
        }
