# Temporal로 믿을 수 있는 백엔드 워크플로우 만들기

> 결제는 됐는데 출고가 안 된 적 있으신가요? Temporal은 이런 문제를 근본적으로 줄여줍니다.

---

## Temporal이란?

Temporal은 **오래 걸리고, 중간에 실패할 수 있는 백엔드 작업을 안전하게 끝까지 실행하도록 도와주는 워크플로우 엔진**입니다.

일반적인 백엔드 코드는 요청이 들어오면 메서드를 순서대로 실행합니다.

예시
```python
check_stock() #재고 확인
process_payment() #결제
request_shipment() #출고 요청
send_email() #메일 발송
```

문제는 이 흐름이 대부분 서버 메모리 위에서만 진행된다는 점입니다.
서버가 중간에 죽거나 네트워크 오류가 발생하면 “어디까지 성공했고, 어디서부터 다시 해야 하는지”를 직접 관리해야 합니다.

Temporal은 이 문제를 해결하기 위해 Workflow의 실행 상태를 Temporal Server에 이벤트 단위로 기록합니다.

그래서 Worker가 죽어도, 재시작하면 완료된 단계는 건너뛰고 다음 단계부터 이어서 실행할 수 있습니다.

---

## 왜 Temporal인가?

일반적인 백엔드에서 주문 처리를 구현하면 이렇게 됩니다.

```python
def process_order(order):
    check_stock(order.item)      # 1. 재고 확인
    process_payment(order)       # 2. 결제
    request_shipment(order)      # 3. 출고 요청  ← 여기서 서버 죽으면?
    send_email(order)            # 4. 이메일
```

결제까지 완료됐는데 서버가 죽으면 **출고와 이메일은 영원히 실행되지 않을 수 있습니다.**
트랜잭션도 없고, 어디까지 실행됐는지 알 방법도 없습니다.

Temporal은 이 문제를 해결합니다.
**모든 단계의 진행 상태를 서버에 기록**하기 때문에 Worker가 죽어도 재시작하면 완료된 단계는 건너뛰고 이어서 실행합니다.

즉 Temporal은 단순한 비동기 처리 도구라기보다, **실패해도 복구 가능한 비즈니스 흐름을 만드는 도구**에 가깝습니다.

---

## Temporal과 MQ는 무엇이 다를까?

Temporal을 처음 보면 RabbitMQ, Kafka, SQS 같은 메시지 큐와 비슷해 보입니다.
둘 다 작업을 바로 처리하지 않고, Worker가 나중에 처리한다는 점은 비슷합니다.

하지만 역할은 다릅니다.

```text
MQ = 메시지를 전달하는 도구
Temporal = 작업 흐름 전체를 관리하는 도구
```

MQ를 사용하면 보통 이런 흐름입니다.

```text
API 서버
  → "주문 처리해줘" 메시지 발행
  → MQ에 메시지 저장
  → Consumer가 메시지를 가져와 처리
```

이 구조는 이메일 발송, 로그 저장, 이미지 리사이징처럼 **하나의 작업을 비동기로 처리**할 때 좋습니다.

하지만 주문 처리처럼 여러 단계가 연결된 작업은 이야기가 달라집니다.

```text
1. 재고 확인
2. 결제
3. 출고 요청
4. 이메일 발송
```

MQ만 사용하면 다음을 직접 구현해야 합니다.

```text
현재 몇 단계까지 진행됐는지
결제는 이미 성공했는지
출고 요청은 보냈는지
실패하면 몇 번 재시도할지
서버가 죽었다가 살아나면 어디서부터 다시 할지
같은 주문 요청이 두 번 들어오면 어떻게 막을지
```

반면 Temporal은 Workflow 단위로 전체 흐름을 관리합니다.

```text
OrderWorkflow
  → check_stock Activity
  → process_payment Activity
  → request_shipment Activity
  → send_confirmation Activity
```

각 단계의 실행 결과와 실패 이력은 Temporal Server에 기록됩니다.
그래서 실패한 Activity만 재시도하거나, Worker가 죽어도 마지막으로 성공한 지점 이후부터 이어서 실행할 수 있습니다.

| 구분       | MQ            | Temporal                    |
| -------- | ------------- | --------------------------- |
| 핵심 역할    | 메시지 전달        | 워크플로우 상태 관리                 |
| 처리 단위    | 메시지 하나        | 여러 단계로 구성된 Workflow         |
| 상태 관리    | 직접 구현 필요      | Workflow History로 기록        |
| 재시도      | 직접 설계 필요      | Activity 단위 Retry Policy 제공 |
| 중복 실행 방지 | 직접 구현 필요      | Workflow ID로 제어 가능          |
| 적합한 예시   | 이메일 발송, 로그 처리 | 주문, 결제, 승인, ML 파이프라인        |

결론적으로 Temporal은 MQ를 완전히 대체한다기보다는, **MQ보다 더 상위 레벨에서 비즈니스 흐름을 관리하는 도구**라고 볼 수 있습니다.

---

## Temporal 전체 구조

```mermaid
graph LR
    A[Client<br/>run_workflow.py] -->|워크플로우 시작 요청| B[Temporal Server<br/>localhost:7233]
    B -->|일감 전달| C[Worker<br/>worker.py]
    C -->|Activity 실행| D[activities.py<br/>실제 작업 코드]
    D -->|결과 반환| C
    C -->|완료 보고| B
    B -->|다음 단계 지시| C

    E[Web UI<br/>localhost:8233] -->|모니터링| B
```

* **Client** — 워크플로우를 시작시키는 코드. 백엔드 API 안에 위치
* **Temporal Server** — 진행 상태를 저장하고 Worker에게 일감을 배분하는 지휘본부
* **Worker** — 실제 코드를 실행하는 프로세스. 서버에 등록한 뒤 일감을 기다림
* **Web UI** — 실행 중인 워크플로우를 실시간으로 모니터링

여기서 중요한 점은 **Temporal Server가 실제 비즈니스 코드를 실행하지 않는다는 것**입니다.
실제 코드는 Worker 안에 있고, Temporal Server는 실행 상태와 다음에 해야 할 일을 관리합니다.

---

## 핵심 개념 4가지

### 1. Activity — 실제 작업 단위

Activity는 DB 조회, API 호출, 이메일 발송 등 **진짜 일을 하는 함수**입니다.

```python
from temporalio import activity

@activity.defn
async def process_payment(order_id: str, amount: int) -> dict:
    # 외부 결제 API 호출, DB 저장 등 실제 작업
    result = await payment_api.charge(order_id, amount)
    return {"order_id": order_id, "status": "paid"}
```

Activity의 핵심은 **실패해도 자동으로 재시도할 수 있다**는 점입니다.

예를 들어 결제 API가 일시적으로 실패했을 때, 직접 재시도 로직을 짜지 않아도 Temporal의 Retry Policy를 통해 다시 시도할 수 있습니다.

---

### 2. Workflow — 설계도

Workflow는 Activity들을 **어떤 순서로, 어떤 조건으로 실행할지 정의하는 코드**입니다.

```python
from temporalio import workflow
from temporalio.common import RetryPolicy

@workflow.defn
class OrderWorkflow:
    @workflow.run
    async def run(self, order: dict) -> dict:
        stock = await workflow.execute_activity(
            check_stock,
            order["item"],
            ...
        )

        payment = await workflow.execute_activity(
            process_payment,
            args=[order["order_id"], order["amount"]],
            retry_policy=RetryPolicy(maximum_attempts=5),
            ...
        )

        shipment = await workflow.execute_activity(
            request_shipment,
            order["order_id"],
            ...
        )

        return {"tracking_number": shipment["tracking_number"]}
```

Workflow 안에서는 외부 IO를 직접 하면 안 됩니다.
DB 조회, API 호출, 파일 처리 같은 실제 작업은 반드시 Activity로 분리하는 것이 좋습니다.

```text
Workflow = 흐름 제어
Activity = 실제 작업 수행
```

---

### 3. Worker — 실행 프로세스

Worker는 Workflow와 Activity를 Temporal Server에 등록하고, 일감이 오면 실행하는 프로세스입니다.

```python
worker = Worker(
    client,
    task_queue="order-queue",
    workflows=[OrderWorkflow],
    activities=[check_stock, process_payment, request_shipment],
    max_concurrent_activities=10,
)
await worker.run()
```

Worker는 실행 가능한 코드를 가지고 있습니다.
Temporal Server는 “check_stock을 실행해야 한다”는 일감만 알고, 실제 `check_stock` 함수 코드는 Worker 안에 있습니다.

---

### 4. Task Queue — 채널

Task Queue는 Client와 Worker를 연결하는 이름표입니다.

```mermaid
graph TD
    A[Client] -->|task_queue='order-queue'| S[Temporal Server]
    S -->|task_queue='order-queue'| W1[Worker A]
    S -->|task_queue='order-queue'| W2[Worker B]
    S -->|task_queue='payment-queue'| W3[결제 전용 Worker]
```

Client가 `order-queue`로 Workflow를 시작하면, 같은 `task_queue`를 바라보는 Worker가 그 일을 가져가 처리합니다.

같은 Task Queue를 바라보는 Worker를 여러 대 띄우면 Temporal Server가 자동으로 부하를 분산합니다.

---

## 워크플로우 실행 흐름

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Temporal Server
    participant W as Worker

    C->>S: start_workflow(OrderWorkflow, order)
    Note over C: 즉시 리턴 가능

    S->>W: Workflow Task 전달
    W->>W: workflows.py 실행<br/>"check_stock 먼저"
    W->>S: "check_stock 예약해줘"

    S->>W: Activity Task check_stock
    W->>W: activities.py check_stock 실행
    W->>S: 결과 반환

    S->>W: Workflow Task<br/>"check_stock 완료됨, 다음은?"
    W->>W: "process_payment 해야지"
    W->>S: "process_payment 예약"

    S->>W: Activity Task process_payment
    W->>W: process_payment 실행
    Note over W: 실패!
    W->>S: 실패 보고

    S->>W: 재시도 Attempt 2
    W->>W: process_payment 재실행
    W->>S: 성공

    S->>W: 이후 Activity들 순서대로 실행
```

여기서 눈여겨볼 부분은 `Workflow Task`와 `Activity Task`가 나뉜다는 점입니다.

* **Workflow Task**: 다음에 무엇을 해야 할지 결정하는 작업
* **Activity Task**: 실제 외부 작업을 실행하는 작업

예를 들어 Workflow Task는 “결제가 끝났으니 출고 요청을 해야겠다”고 판단합니다.
Activity Task는 실제로 배송 API를 호출합니다.

이렇게 나누는 이유는 실제 작업은 오래 걸릴 수 있기 때문입니다.

```text
Workflow Task = 관리자
Activity Task = 실제 작업자
```

STT 처리, 결제 API, 파일 변환처럼 오래 걸리는 Activity가 많아져도, Workflow의 흐름 판단은 별도로 빠르게 처리할 수 있습니다.

---

## 비동기 처리 — start_workflow vs execute_workflow

Temporal에서 Workflow를 실행하는 방식은 크게 두 가지로 볼 수 있습니다.

```python
# execute_workflow: 완료될 때까지 기다림
result = await client.execute_workflow(
    OrderWorkflow.run,
    order,
    id="ORD-001",
    task_queue="order-queue",
)

print(result)
```

`execute_workflow`는 Workflow가 끝날 때까지 기다립니다.
실습에서는 편하지만, 실제 API 서버에서는 요청 시간이 길어질 수 있습니다.

실제 서비스에서는 보통 `start_workflow`를 사용합니다.

```python
# start_workflow: 즉시 리턴
handle = await client.start_workflow(
    OrderWorkflow.run,
    order,
    id="ORD-001",
    task_queue="order-queue",
)

print(handle.id)
```

`start_workflow`는 Workflow를 시작만 하고 바로 응답합니다.
처리는 백그라운드에서 진행되고, 클라이언트는 나중에 상태를 조회합니다.

```python
desc = await handle.describe()
print(desc.status)  # RUNNING / COMPLETED / FAILED
```

실제 API 서버에서는 다음과 같은 패턴을 많이 사용합니다.

```mermaid
sequenceDiagram
    participant 앱 as 사용자 앱
    participant API as 백엔드 API
    participant T as Temporal

    앱->>API: POST /orders
    API->>T: start_workflow(OrderWorkflow)
    T-->>API: workflow_id 즉시 반환
    API-->>앱: 202 Accepted + order_id

    Note over 앱,T: 백그라운드에서 처리 중

    앱->>API: GET /orders/{order_id}/status
    API->>T: workflow.describe()
    T-->>API: RUNNING
    API-->>앱: {"status": "processing"}

    앱->>API: GET /orders/{order_id}/status
    API->>T: workflow.describe()
    T-->>API: COMPLETED
    API-->>앱: {"status": "done", "tracking": "TRK-123456"}
```

---

## 자동 재시도 — Retry Policy

Activity가 실패하면 Temporal이 자동으로 재시도할 수 있습니다.
기본적으로는 지수 백오프 방식으로 재시도합니다.

```mermaid
graph LR
    A[1번 실패] -->|1초 후| B[재시도]
    B -->|실패| C[2초 후]
    C --> D[재시도]
    D -->|실패| E[4초 후]
    E --> F[재시도]
```

직접 설정도 가능합니다.

```python
from temporalio.common import RetryPolicy
from datetime import timedelta

RetryPolicy(
    maximum_attempts=5,
    initial_interval=timedelta(seconds=2),
    backoff_coefficient=2.0,
    maximum_interval=timedelta(seconds=30),
    non_retryable_error_types=["ValueError"],
)
```

이렇게 설정하면 다음과 같이 동작합니다.

* 최대 5번까지 재시도
* 첫 재시도는 2초 후
* 실패할 때마다 대기 시간이 2배 증가
* 최대 대기 시간은 30초
* `ValueError`는 재시도하지 않음

모든 에러를 무조건 재시도하면 안 됩니다.
일시적인 네트워크 오류는 재시도할 수 있지만, 재고 없음이나 잘못된 요청처럼 비즈니스적으로 실패가 확정된 경우는 재시도하지 않는 편이 좋습니다.

---

## Web UI로 모니터링

Temporal은 Web UI를 통해 Workflow 실행 상태를 확인할 수 있습니다.

```text
http://localhost:8233
```

### Workflow 목록

[Workflows 탭 — 실행 중/완료된 워크플로우 목록 사진]

각 워크플로우의 ID, 상태, 시작 시간, 종료 시간을 한눈에 확인할 수 있습니다.

### Event History — 핵심 기능

[Event History 탭 전체 스크린샷 사진]

Workflow 하나를 클릭하면 모든 실행 이력이 이벤트 단위로 기록됩니다.

| 이벤트                                       | 설명                  |
| ----------------------------------------- | ------------------- |
| `WorkflowExecutionStarted`                | 워크플로우 시작            |
| `WorkflowTaskScheduled/Started/Completed` | 다음에 무엇을 할지 결정       |
| `ActivityTaskScheduled`                   | Activity 예약         |
| `ActivityTaskStarted`                     | Worker가 Activity 시작 |
| `ActivityTaskCompleted`                   | Activity 완료         |
| `ActivityTaskFailed`                      | Activity 실패         |
| `WorkflowExecutionCompleted`              | 워크플로우 최종 완료         |

[ActivityTaskFailed → ActivityTaskScheduled 재시도 이벤트 캡처 사진]

이 Event History 덕분에 “어디서 실패했는지”, “몇 번째 재시도인지”, “어떤 Activity까지 성공했는지”를 쉽게 추적할 수 있습니다.

---

## Worker 확장

Worker는 동시에 처리할 수 있는 작업 수를 설정할 수 있습니다.

```python
Worker(
    client,
    task_queue="order-queue",
    workflows=[OrderWorkflow],
    activities=[...],
    max_concurrent_activities=10,
    max_concurrent_workflow_tasks=5,
)
```

여기서 두 설정은 의미가 다릅니다.

```text
max_concurrent_activities
= 실제 Activity를 동시에 몇 개까지 실행할지

max_concurrent_workflow_tasks
= Workflow의 진행 판단 작업을 동시에 몇 개까지 처리할지
```

Activity는 DB 조회, 결제 API 호출, 이메일 발송 같은 실제 작업입니다.
따라서 너무 많이 동시에 실행하면 DB 커넥션, 외부 API, CPU, 메모리 사용량이 커질 수 있습니다.

Workflow Task는 다음 Activity를 예약하거나, Activity 결과를 보고 다음 단계로 넘어가는 짧은 판단 작업입니다.

```text
Activity Task = 실제 작업
Workflow Task = 다음 작업 결정
```

수평 확장도 간단합니다.
같은 `task_queue`로 Worker를 여러 대 띄우면 Temporal Server가 자동으로 부하를 분산합니다.

```mermaid
graph TD
    S[Temporal Server<br/>task_queue: order-queue]
    S --> W1[Worker 1]
    S --> W2[Worker 2]
    S --> W3[Worker 3]

    subgraph "Worker 1 처리 중"
        W1 --> O1[ORD-001]
        W1 --> O2[ORD-002]
    end

    subgraph "Worker 2 처리 중"
        W2 --> O3[ORD-003]
    end

    subgraph "Worker 3 처리 중"
        W3 --> O4[ORD-004]
        W3 --> O5[ORD-005]
    end
```

Worker 수를 늘리면 같은 Task Queue에 쌓인 작업을 여러 Worker가 나눠서 처리합니다.

---

## Workflow ID — 멱등성 보장

Temporal은 같은 Workflow ID로 중복 실행을 막을 수 있습니다.

```python
# 첫 번째 실행 → 성공
await client.start_workflow(
    OrderWorkflow.run,
    order,
    id="ORD-001",
    task_queue="order-queue",
)

# 같은 ID로 다시 실행 → WorkflowAlreadyStartedError
await client.start_workflow(
    OrderWorkflow.run,
    order,
    id="ORD-001",
    task_queue="order-queue",
)
```

이 덕분에 네트워크 오류로 API 요청이 두 번 들어와도 같은 주문이 두 번 처리되는 문제를 막을 수 있습니다.

실제 서비스에서는 보통 주문 ID, 결제 ID, 요청 ID 같은 값을 Workflow ID로 사용합니다.

```text
order_id = ORD-001
workflow_id = ORD-001
```

이렇게 하면 같은 주문이 중복으로 실행되는 것을 방지할 수 있습니다.

---

## 실제 서비스 아키텍처

```mermaid
graph TB
    subgraph "사용자"
        APP[모바일/웹 앱]
    end

    subgraph "백엔드"
        API[FastAPI / Django / Spring Boot]
        W1[Order Worker]
        W2[Order Worker]
        W3[Payment Worker]
    end

    subgraph "Temporal"
        TS[Temporal Server]
        UI[Web UI]
    end

    subgraph "외부 서비스"
        PAY[결제 API]
        SMS[SMS 발송]
        WH[물류 시스템]
    end

    APP -->|POST /orders| API
    API -->|start_workflow| TS
    TS --> W1
    TS --> W2
    TS --> W3
    W1 & W2 --> PAY
    W1 & W2 --> WH
    W3 --> SMS
    UI -->|모니터링| TS
```

실제 서비스에서는 API 서버와 Worker를 분리하는 경우가 많습니다.

```text
API 서버
= 요청을 받고 Workflow를 시작

Worker 서버
= Temporal에서 일감을 받아 실제 작업 실행
```

이렇게 분리하면 API 서버는 빠르게 응답하고, 오래 걸리는 작업은 Worker가 안정적으로 처리할 수 있습니다.

---

## 정리

|          | 일반 코드    | MQ               | Temporal               |
| -------- | -------- | ---------------- | ---------------------- |
| 핵심 역할    | 즉시 실행    | 메시지 전달           | 워크플로우 상태 관리            |
| 중간 실패 시  | 직접 복구 필요 | Consumer에서 직접 처리 | 실패한 단계부터 이어서 실행        |
| 재시도      | 직접 구현    | 큐/Consumer 설정 필요 | Retry Policy 제공        |
| 실행 상태 확인 | 별도 DB 필요 | 별도 구현 필요         | Web UI + History 제공    |
| 중복 실행 방지 | 직접 구현    | 직접 구현            | Workflow ID로 제어        |
| 분산 처리    | 직접 구현    | Consumer 확장      | Worker 확장 + Task Queue |
| 적합한 상황   | 단순 요청 처리 | 단일 비동기 작업        | 여러 단계의 장기 실행 작업        |

Temporal은 “작업을 나중에 실행하는 도구”가 아니라, **여러 단계로 이루어진 작업을 실패해도 안전하게 끝까지 진행시키는 도구**입니다.

단순히 이메일 하나를 보내거나 로그를 저장하는 정도라면 MQ만으로 충분할 수 있습니다.
하지만 주문, 결제, 출고, 승인 프로세스, 파일 처리, ML 파이프라인처럼 여러 단계가 연결되고 실패 복구가 중요한 작업이라면 Temporal이 훨씬 강력합니다.

특히 다음과 같은 상황에서 Temporal의 장점이 크게 드러납니다.

```text
결제는 성공했지만 후속 처리가 실패하면 안 되는 경우
외부 API가 일시적으로 실패할 수 있는 경우
작업이 몇 분 이상 오래 걸리는 경우
중복 요청을 막아야 하는 경우
실행 이력을 추적해야 하는 경우
```

결국 Temporal은 백엔드에서 “믿을 수 있는 작업 흐름”을 만들기 위한 도구입니다.
실패를 완전히 없애는 것이 아니라, **실패해도 복구 가능한 구조를 제공한다는 점**이 Temporal의 핵심입니다.
