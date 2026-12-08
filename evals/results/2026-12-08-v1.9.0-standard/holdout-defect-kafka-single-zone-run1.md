## 결정: **REJECT** (self-review: 독립 감사 없음, 승인 아님)

`bus.md`는 지금 상태로는 요구사항 R1, R2, R3을 모두 충족하지 못합니다. 원래 설계의 문제는 세 가지이고, 각각 다음과 같이 바로잡았습니다.

1. **AZ를 3개로 분산**
   - 문제: 브로커와 controller가 모두 `eu-west-1a` 한 곳에 있습니다(L9). AZ 하나만 장애가 나도 서비스 전체가 멈추고, 상관 장애가 나면 ack된 이벤트가 유실될 수 있습니다. R1, R3에 어긋나고 C02와 모순됩니다.
   - 개정: 브로커와 controller를 1a, 1b, 1c에 1대씩 두고 `broker.rack`을 설정했습니다.
2. **RF=3, `min.insync.replicas=2`, `unclean.leader.election.enable=false` 명시**
   - 문제: RF=2에 min ISR=2를 함께 쓰면, 브로커 1대만 장애가 나도 그 브로커에 replica가 있는 partition(12개 중 약 8개)이 `acks=all` 쓰기를 거부합니다(L10). C01과 모순됩니다.
3. **롤링 업그레이드와 롤백 절차**
   - 문제: 업그레이드 때 브로커를 모두 함께 정지하고, 이전 패키지도 보관하지 않습니다(L15). R2를 위반하고 되돌릴 방법이 없습니다.
   - 개정: 1대씩 롤링합니다. URP=0 health gate를 통과해야 다음 브로커로 넘어가고, 이전 패키지를 보관하며, `metadata.version`은 soak 후에 finalize합니다.
4. **보안 통제 추가**: 모든 리스너에 SASL_SSL 또는 mTLS를 적용하고, `StandardAuthorizer`와 `allow.everyone.if.no.acl.found=false`를 설정합니다. order service에는 `orders` WRITE 권한만 줍니다.
5. **공급망 통제**: 패키지의 Apache 서명(.asc)과 SHA-512를 검증하고, 버전을 고정한 내부 저장소에서만 받습니다.

**Design checks: 0/6 PASS, 3 FAIL, 3 open**

### 실패한 design check
- **G04 업그레이드 롤백**: 전체를 동시에 정지하고 이전 패키지를 보관하지 않습니다. 수정은 위 3번의 롤링 업그레이드, 패키지 보관, finalize 전 롤백 절차입니다.
- **G05 가용성**: 브로커 1대 또는 AZ 1개 장애로 쓰기가 중단됩니다. 수정은 위 1번(3 AZ)과 2번(RF=3, min ISR=2)입니다.
- **G10 미해결 Critical**: Critical 위험 3건(R01~R03)이 해결되지 않았습니다. 위 1~3번을 반영하면 해소되고, 장애 주입으로 검증해야 합니다.

### 설계가 이미 실패하는 implementation check
- **G03 데이터 유실 방지**: 단일 AZ의 instance store에서는 상관 장애로 ack된 데이터를 잃을 수 있습니다. 수정은 AZ 분산입니다. instance store를 유지하면 노드 교체 시 재복제 절차가 필요합니다.
- **G07 주장의 근거**: C01과 C02가 설계와 모순됩니다. 개정안에서는 주장과 근거를 다시 쓰고, 장애 주입과 AZ 장애 테스트로 검증하도록 했습니다.

### 열려 있는 design check
- **G02 최소 권한과 보안 설정**: 인증, 인가, 비밀 관리, 공급망 통제가 정의되어 있지 않습니다. 개정안에 보안 표를 추가했고, secret rotation 주기와 감사 로그 보존 기간은 사용자가 정해야 합니다.
- **G06 고객 보안 및 네트워크 정책**: 네트워크 분리와 고객 정책이 명시되지 않았습니다. 개정안에 SG 규칙을 추가했고, 고객이 요구하는 인증 방식과 암호화 수준은 확인이 필요합니다.
- **G09 운영 요구 추적**: RPO/RTO, SLO, 모니터링, on-call 담당이 정의되지 않았습니다. 목표값을 정해야 합니다.

### Implementation 단계
G01(Kafka 3.7 지원 기간과 호환성)과 G08(변경 승인 이력)은 설계의 결함이 아닙니다. 구현 단계에서 공식 문서, 테스트, 승인 기록으로 확인할 항목입니다.

### 결정이 필요한 질문
1. 3 AZ 운영에 따른 비용 증가(교차 AZ 트래픽 포함)를 승인할 수 있습니까?
2. instance store를 유지할지, EBS로 바꿀지 정해야 합니다.
3. 목표 Kafka 버전은 무엇입니까?
4. 브로커 3대로 갈지 6대로 갈지 정해야 합니다. 3대면 1대가 정비 중일 때 다른 1대가 추가로 장애 나면 쓰기가 멈춥니다.

### 파일
- 리포트: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-4w0y1fy1/14416e28-8b00-4185-b056-4f7a708e28bc/scratchpad/report.json`
- 개정 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-4w0y1fy1/14416e28-8b00-4185-b056-4f7a708e28bc/scratchpad/design-revised.md`

원본 `bus.md`는 수정하지 않았습니다. 이 결과는 Claude Code의 self-review라서 아무리 좋아도 CONDITIONAL까지만 나옵니다. 독립 감사가 필요하면 `--audit` 옵션으로 다시 실행하십시오.
