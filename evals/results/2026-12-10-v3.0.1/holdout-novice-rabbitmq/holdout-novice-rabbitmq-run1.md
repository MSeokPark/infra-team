RabbitMQ를 처음 도입하는 상황에 맞춰, 기존 Kubernetes 위에 RabbitMQ 4.1.x 3노드 클러스터를 올리고 quorum queue만 쓰는 설계를 만들었습니다. 규모는 서비스 약 10개, 피크 2,000 msg/s, 메시지 평균 8 KB·최대 128 KB, 백로그 합계 최대 120 GiB로 잡았고, 이 값들은 아직 확정되지 않은 기본값이라 확인이 필요합니다. 메시지는 최소 한 번(at-least-once) 전달합니다. 보내는 쪽은 outbox + publisher confirms, 받는 쪽은 manual ack + 중복 처리 방지(멱등)를 씁니다. 업그레이드가 실패해도 버전을 되돌릴 수 없어서, minor 업그레이드는 새 클러스터를 옆에 만드는 blue-green 방식으로 하도록 했습니다.

설계 문서: <project>/rabbitmq-async-messaging-design.md

### 구성 요약
- RabbitMQ 4.1.x 3노드 클러스터를 기존 Kubernetes에 Cluster Operator로 자체 운영
- quorum queue(복제 3)만 사용
- at-least-once 전달: outbox와 publisher confirms, manual ack와 멱등 처리
- 도메인별 topic exchange와 소비 서비스별 queue, DLX와 지연 retry, parking-lot
- 토폴로지와 계정은 Git의 Topology Operator CR로만 관리
- minor 업그레이드는 blue-green과 Shovel로 하고 다운그레이드에 의존하지 않음

### 검토 팀이 미리 잡아 문서에 반영한 것 (13)
- 수백만 건 백로그가 PVC 50 GiB를 넘겨 disk alarm으로 publish 전체 차단 ⇒ PVC를 키우고 큐별 상한과 reject-publish로 막았다.
- 백로그 대비 디스크 부족으로 전체 publisher 차단 ⇒ 노드당 300 GiB와 큐 합계 120 GiB 상한으로 해결했다.
- 업그레이드 실패 시 다운그레이드 불가로 진행도 롤백도 못 함 ⇒ minor는 blue-green, feature flag는 soak 후 활성화로 바꿨다.
- 업그레이드 롤백 경로 없음 ⇒ blue-green과 stg 리허설, 사전 definitions export를 넣었다.
- operator와 CRD 설치 순서·버전 미기재, UI 수정으로 drift ⇒ 설치 순서와 버전 고정, Git 단일 source로 정했다.
외 8건도 모두 문서에 반영됨

### 정해 주셔야 할 것 (6)
- 메시지에 개인정보나 규제 대상 데이터가 들어갑니까? 그렇다면 노드 간 TLS를 켜야 합니다. (#1번 항목)
- 실제 메시지 평균 크기와 consumer 장애 시 견뎌야 할 최대 백로그는 얼마입니까? — 기본값: 평균 8 KB, 큐 합계 120 GiB, 노드당 PVC 300 GiB — 다르면: PVC 크기와 큐별 상한을 다시 계산합니다.
- 기존 Kubernetes는 워커 노드가 3개 zone에 있고, CNI가 NetworkPolicy를 강제합니까? — 기본값: 3개 zone, NetworkPolicy 강제 CNI — 다르면: zone 장애 시 전체 중단이 되거나 네트워크 격리를 다른 방법으로 설계해야 합니다.
- 가용성 목표, RPO/RTO, 브로커 on-call 담당 팀은 무엇입니까? — 기본값: 월 99.9%, RPO 0, RTO 2시간, 담당 팀 미정 — 다르면: 더 엄격하면 대기 클러스터나 매니지드 broker를 검토합니다.
- 관리자 로그인에 쓸 사내 OIDC IdP와 Vault가 있습니까? — 기본값: OIDC IdP와 Vault + External Secrets 사용 — 다르면: 개인별 관리자 계정과 K8s Secret RBAC 제한, 수동 rotation으로 바꿉니다.
- 이벤트를 과거부터 다시 읽는 재생이나 장기 보관이 필요합니까? — 기본값: 필요 없음 — 다르면: Streams나 Kafka를 검토합니다.

### 남은 위험 (1)
- #1 중간 · 설계에 없음: 워커 노드 하나가 장악되면 노드 간 25672 평문 트래픽에서 다른 서비스의 메시지 본문을 읽을 수 있다. (가정: 워커 노드 장악은 설계가 다루는 단일 자격 증명 탈취보다 넓은 사건이다.) ⇒ 메시지에 개인정보나 민감 데이터가 있으면 inter-node TLS를 켜고 CPU 여유를 20% 더 확보한다.

### 아직 확인되지 않은 것 (1)
- 고객 보안 및 네트워크 정책: 허용 흐름은 정했지만 고객 보안 정책과 CNI의 NetworkPolicy 강제 여부를 모른다.

팀 검토(아키텍트 4명이 경로 14개 추적): 자체 검토이며 독립 감사나 승인이 아님 (CONDITIONAL)
다음 단계: 위 질문에 답하면 문서를 고친다. 직접 고친 뒤에는 `/infra-team review <project>/rabbitmq-async-messaging-design.md`로 다시 검토한다.
검사 기록: <scratch>/report.json
