import asyncio
import sys
from temporalio.client import Client, WorkflowExecutionStatus


async def main():
    workflow_id = sys.argv[1] if len(sys.argv) > 1 else "ORD-20260615-001"

    client = await Client.connect("localhost:7233")
    handle = client.get_workflow_handle(workflow_id)
    desc = await handle.describe()

    status = desc.status
    print(f"\n워크플로우 ID: {workflow_id}")
    print(f"상태: {status.name}")

    if status == WorkflowExecutionStatus.COMPLETED:
        result = await handle.result()
        print(f"\n결과:")
        for k, v in result.items():
            print(f"  {k}: {v}")
    elif status == WorkflowExecutionStatus.RUNNING:
        print("아직 처리 중입니다. 잠시 후 다시 확인하세요.")
    elif status == WorkflowExecutionStatus.FAILED:
        print("워크플로우 실패.")


if __name__ == "__main__":
    asyncio.run(main())
