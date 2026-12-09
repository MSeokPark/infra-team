현재 저장소가 비어 있어서(커밋 없음) 특정 서비스 구조에 맞추지 않고, 처음 도입할 때 바로 쓸 수 있는 일반적인 기본 설계로 정리했습니다. 마지막 질문에 답해 주시면 실제 서비스에 맞게 구체화하겠습니다.

---

# RabbitMQ 비동기 처리 기본 설계

## 0. 먼저 확인할 것: RabbitMQ가 맞는 용도인가

| RabbitMQ가 잘 맞는 경우 | Kafka 같은 다른 도구가 나은 경우 |
|---|---|
| 작업 위임(메일 발송, 리포트 생성, 후처리) | 지난 이벤트를 다시 읽어야 함 (재처리, 새 컨슈머가 처음부터 읽기) |
| 라우팅 규칙이 다양함 | 초당 수십만 건 이상을 장기 보관해야 함 |
| 메시지 단위로 ack, 재시도, DLQ 처리 | 스트림 분석, 이벤트 소싱 |

서비스 간 작업 분배와 이벤트 알림이 목적이라면 RabbitMQ가 적합합니다.

## 1. 메시지는 두 종류로 나눕니다

| 구분 | Command (명령) | Event (사실 통지) |
|---|---|---|
| 의미 | "이거 해줘" | "이런 일이 일어났어" |
| 예시 | `notification.email.send` | `order.order.created` |
| 수신자 | 정확히 1개 서비스 | 0~N개 서비스 |
| 이름 | 동사형 | 과거형 |
| 발행자가 수신자를 아는가 | 안다 | 모른다 (느슨한 결합) |

이 구분이 섞이면 나중에 토폴로지가 꼬이기 쉬우니 처음부터 나눠 두는 게 좋습니다.

## 2. 토폴로지

```
[order-service] ──publish──▶  Exchange: order.events (topic)
                                 │ routing key: order.order.created
                 ┌───────────────┼────────────────────┐
                 ▼               ▼                    ▼
   Queue: payment-service.   Queue: notification-   Queue: analytics.
          order-created          service.order-*        order-all
                 │               │                    │
          [payment-service] [notification-service] [analytics]
                 │ 실패 N회
                 ▼
   Exchange: dlx ─▶ Queue: payment-service.order-created.dlq
```

**규칙**
- **Exchange는 발행하는 도메인(서비스)마다 하나**, 타입은 `topic`으로 둡니다. 예: `order.events`, `notification.commands`
- **Queue는 받는 서비스와 용도마다 하나씩** 둡니다. 큐의 소유자는 받는 쪽 서비스입니다.
- **Routing key 형식**: `<도메인>.<엔티티>.<행위>` (예: `order.order.created`, `order.payment.failed`)
- **Queue 이름 형식**: `<소비서비스>.<용도>` (예: `payment-service.order-created`)
- 기본 exchange(`""`)로 큐 이름을 직접 지정해 보내는 방식은 쓰지 않습니다. 이렇게 하면 발행자와 소비자가 강하게 묶입니다.

## 3. 큐 설정

- **Quorum Queue를 기본으로** 사용합니다 (`x-queue-type: quorum`). RabbitMQ 4.x에서는 classic mirrored queue가 제거되었고, 내구성이 필요한 큐는 quorum queue가 표준입니다.
- 메시지는 `delivery_mode=2`(persistent)로 보냅니다.
- 큐 길이 상한(`x-max-length`)과 `overflow: reject-publish`를 정해 둡니다. 컨슈머가 죽었을 때 브로커 메모리와 디스크가 터지는 일을 막기 위해서입니다.
- 임시 큐(auto-delete, exclusive)는 RPC 응답용처럼 꼭 필요한 경우에만 씁니다.

## 4. 신뢰성: 메시지를 잃지 않기 위한 5가지

1. **Publisher Confirms 활성화**: 브로커가 메시지를 받았다고 확인한 뒤에 성공으로 처리합니다.
2. **`mandatory` 플래그 또는 Alternate Exchange 설정**: 라우팅되지 않은 메시지가 조용히 사라지는 것을 막습니다.
3. **Manual ack**: 처리가 끝난 뒤 ack를 보냅니다. auto-ack는 사용하지 않습니다.
4. **Prefetch(QoS) 설정**: 10~50 정도로 시작해 처리 시간에 맞춰 조정합니다. 설정하지 않으면 한 컨슈머가 메시지를 전부 가져가 버립니다.
5. **Transactional Outbox 패턴**: DB 커밋과 메시지 발행 사이의 불일치를 막습니다.
   ```
   [트랜잭션] 비즈니스 데이터 저장 + outbox 테이블에 이벤트 INSERT
   [별도 relay] outbox 조회 → publish → confirm 받으면 sent 표시
   ```
   이 패턴 없이 "DB 저장 후 publish"를 하면, 그 사이에 장애가 났을 때 이벤트가 유실됩니다.

**전달 보장은 at-least-once입니다.** 같은 메시지가 두 번 올 수 있으므로 **모든 컨슈머는 멱등성을 보장해야** 합니다.
- `message_id`를 기준으로 `processed_messages` 테이블에 UNIQUE 제약을 걸고, 이미 처리한 메시지는 건너뜁니다.
- 또는 비즈니스 연산 자체를 멱등하게 만듭니다 (upsert, 상태 전이 검사 등).

## 5. 재시도와 DLQ

```
처리 실패
 ├─ 일시적 오류 (타임아웃, 외부 API 5xx) → 지연 후 재시도
 └─ 영구적 오류 (검증 실패, 파싱 불가)  → 바로 DLQ로 보냄 (재시도해도 소용없음)
```

**지연 재시도 구성** (TTL과 DLX 사용, 플러그인 불필요):
```
main queue ──nack──▶ retry.5s queue (TTL 5s, DLX → main)
                 ──▶ retry.30s queue (TTL 30s)
                 ──▶ retry.5m queue (TTL 5m)
                 ──▶ 최대 횟수 초과 → .dlq (parking lot)
```
- 재시도 횟수는 헤더(`x-retry-count`)로 셉니다.
- quorum queue의 `delivery-limit`(4.x 기본값 20)도 함께 걸어 두면 무한 재전달을 막는 안전장치가 됩니다.
- **DLQ는 모니터링과 알림 대상**입니다. 메시지를 확인한 뒤 수동으로 다시 넣는 도구(스크립트나 관리 UI의 shovel)를 준비해 두세요.

## 6. 메시지 포맷 (envelope)

```json
{
  "message_id": "01JF3K...(UUIDv7/ULID)",
  "type": "order.order.created",
  "version": 1,
  "occurred_at": "2026-12-09T14:00:00Z",
  "producer": "order-service",
  "correlation_id": "req-abc123",
  "payload": { "order_id": "O-1001", "amount": 35000 }
}
```
- AMQP 속성(`message_id`, `type`, `content_type`, `correlation_id`)에도 같은 값을 넣어 두면 브로커 쪽에서 추적하기 쉽습니다.
- **스키마는 하위 호환만 허용**합니다 (필드 추가만 가능, 삭제나 의미 변경 금지). 깨지는 변경이 필요하면 `version`을 올리고 일정 기간 두 버전을 함께 발행합니다.
- 페이로드는 가급적 작게 유지합니다. 큰 데이터는 S3 같은 저장소에 두고 참조만 보냅니다.
- `correlation_id`는 분산 트레이싱(OpenTelemetry) 컨텍스트와 연결합니다.

## 7. 순서 보장

- 기본적으로 **컨슈머가 여러 개면 처리 순서가 보장되지 않습니다.** 설계할 때 순서에 의존하지 않는 것이 가장 좋습니다 (상태 버전이나 타임스탬프로 오래된 이벤트를 무시하는 방식).
- 꼭 순서가 필요하면 다음 중 하나를 씁니다.
  - **Single Active Consumer**: 큐 전체를 순서대로 처리하지만 처리량이 줄어듭니다.
  - **Consistent Hash Exchange**: 엔티티 ID로 큐를 나눠, 엔티티 단위로만 순서를 보장합니다.

## 8. 클라이언트 사용 규칙

- **Connection은 프로세스당 1~2개**(publish용과 consume용 분리), **Channel은 스레드나 작업 단위로** 엽니다. 메시지마다 connection을 여는 것은 대표적인 안티패턴입니다.
- 자동 재연결과 토폴로지 복구를 켜 둡니다 (대부분의 클라이언트 라이브러리가 지원).
- 종료할 때는 graceful shutdown 순서를 지킵니다: 새 메시지 수신 중단 → 처리 중인 메시지 완료 및 ack → 연결 종료.

## 9. 인프라와 운영

| 항목 | 권장 |
|---|---|
| 구성 | **3노드 클러스터** (quorum 과반 유지). k8s라면 RabbitMQ Cluster Operator 사용 |
| 관리형 대안 | Amazon MQ for RabbitMQ, CloudAMQP (운영 인력이 적다면 고려) |
| 환경 분리 | vhost를 환경별 또는 시스템별로 분리 (`/prod`, `/staging`) |
| 권한 | **서비스마다 계정 분리**, 필요한 exchange와 queue에만 configure/write/read 권한 부여 |
| 보안 | TLS 활성화, `guest` 계정 삭제 |
| 토폴로지 관리 | 코드로 관리 (Terraform rabbitmq provider 또는 definitions.json). 운영 환경에서 앱이 임의로 큐를 선언하지 않도록 함 |
| 모니터링 | `rabbitmq_prometheus` 플러그인과 Grafana 공식 대시보드 |
| 핵심 알림 | 큐 적체(ready 메시지 수 증가 추세), unacked 급증, **컨슈머 수 0**, DLQ 메시지 > 0, memory/disk alarm, 노드 다운 |

## 10. 도입 순서 제안

1. **파일럿 1건**: 실패해도 영향이 적은 비동기 작업(알림 발송 등) 하나로 시작합니다.
2. 공통 라이브러리나 모듈을 만듭니다: envelope, publisher confirm, 재시도와 DLQ, 멱등성 처리, 트레이싱을 한 번만 구현하고 모든 서비스가 재사용합니다. **이 단계가 가장 중요합니다.**
3. 모니터링과 알림, DLQ 처리 절차(런북)를 갖춥니다.
4. 장애 테스트를 합니다: 브로커 노드 kill, 컨슈머 kill, 네트워크 단절 상황에서 유실이나 중복이 생기는지 확인합니다.
5. 그다음에 대상 업무를 넓힙니다. 이 시점에 outbox를 적용합니다.

## 자주 겪는 함정

- auto-ack를 써서 컨슈머가 죽으면 메시지가 유실됨
- prefetch를 설정하지 않아 한 인스턴스에 메시지가 몰림
- 멱등성 없이 at-least-once를 써서 결제나 알림이 중복됨
- 처리 실패 시 `requeue=true`로 무한 루프가 생겨 CPU 100%
- DLQ를 아무도 안 봐서 몇 주 뒤에야 유실을 발견함
- 동기 응답이 필요한 호출을 RabbitMQ RPC로 억지로 구현함. 이런 경우는 HTTP나 gRPC가 낫습니다.

---

**더 구체화하려면 알려주세요:**
1. 서비스 언어/프레임워크 (Spring, NestJS, Python 등) → 공통 모듈 코드 예시를 드릴 수 있습니다
2. 배포 환경 (k8s, VM, 관리형 서비스 사용 여부)
3. 처음 붙일 실제 유스케이스와 예상 트래픽 (초당 메시지 수)
4. 순서 보장이나 정확히 한 번 처리가 필요한 업무가 있는지

원하시면 팀에 공유할 수 있게 문서 형태로도 정리해 드리겠습니다.
