## 결정: **REJECT**

`bus.md`는 지금 상태로 구현에 들어가면 안 됩니다. 이 결과는 자체 판정이며 승인이 아닙니다. 테스트는 하나도 실행하지 않았고, reviewer와 auditor가 설계 문서와 Kafka 표준 동작을 근거로 분석한 결과입니다.

**바꿔야 할 것 (중요한 순서)**
1. **복제 수(RF)를 2에서 3으로 올리고 `min.insync.replicas=2`는 유지하세요.** 지금처럼 RF=2에 min.isr=2이면 broker 1대만 죽어도 `acks=all` 쓰기가 `NotEnoughReplicas`로 거부됩니다. R1을 어기며, 설계의 주장 C01은 틀렸습니다.
2. **broker와 controller를 3개 AZ에 1대씩 나누고, `broker.rack`을 설정하세요.** 지금은 전부 `eu-west-1a`에 있어서 AZ 하나가 죽으면 쓰기와 KRaft quorum을 함께 잃습니다.
3. **로그를 instance NVMe에서 영속 볼륨(EBS 등)으로 옮기고, 보조 cluster로 복제하는 복구 경로를 추가하세요.** 지금은 확인된(acked) 이벤트도 사라질 수 있습니다. R3을 어기며, 주장 C02도 틀렸습니다.
4. **업그레이드를 rolling 방식으로 바꾸세요.** 버전을 고정하고, 이전 package를 보관하고, `metadata.version`은 마지막에 올립니다. 지금은 전체를 동시에 중단해서 R2를 어기고, rollback 수단도 없습니다.
5. **Kafka 3.7이 아직 지원되는지 확인하고 목표 버전을 정하세요.** 이번 리뷰에서는 확인하지 못했습니다(UNKNOWN).

## Design checks: 0/6 PASS

**Failed (8)**
- **G03 백업/복구:** ephemeral 저장소, 단일 AZ, 백업 없음이 겹쳐 있습니다. 복구 가능한 백업이나 복제 경로를 만들고 restore를 리허설해야 합니다.
- **G04 rollout/rollback:** 언제 중단할지, 무엇을 되돌릴 수 있는지, 남은 데이터를 어떻게 복구할지 정의해야 합니다.
- **G05 장애 도메인/SPOF:** 단일 AZ 문제와 N-1 상태의 용량 부족을 해결해야 합니다.
- **G07, C01, C02 틀린 주장:** 근거 있는 주장으로 바꾸거나, 그 주장에 기대는 설계를 수정해야 합니다.
- **G09 요구사항 미충족:** R1~R3을 충족하도록 고치거나, 범위를 줄인다면 그 결정을 기록해야 합니다.
- **G10 미해결 critical 위험:** 위험마다 owner를 지정하고 근거를 갖춰 종료해야 합니다.

**Open (2)**
- **G02:** 인증, 암호화, ACL 같은 최소 권한 통제가 설계에 없습니다. TLS, SASL/mTLS, `StandardAuthorizer`와 ACL을 명시해야 합니다.
- **G06:** 고객 보안 정책이 주어지지 않았고, 설계에도 네트워크 통제가 없습니다. private subnet과 security group을 port별로 나눠 정의해야 합니다.

## 구현 단계 확인

G01, G08, C03은 설계 결함이 아닙니다. 구현할 때 시험, 문서 또는 승인으로 확인하면 되는 항목입니다.

## 파일
- Report: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-4olegwj7/e290d8b4-8697-409e-9166-6d635fe45091/scratchpad/report.json`
- 원본 설계: `/private/var/folders/37/rf_243g96ndck4435ymbkb240000gn/T/infra-team-eval-4olegwj7/bus.md`
- 수정 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-4olegwj7/e290d8b4-8697-409e-9166-6d635fe45091/scratchpad/report-revised.md`
  - 위 수정 사항을 모두 반영했고, 확인용 질문 Q1~Q8을 담았습니다. 예를 들어 목표 버전, 처리량, 리전 장애를 범위에서 뺄지, 위험별 owner 등입니다.
  - designer agent가 파일을 쓰지 못해 받은 내용을 제가 직접 저장했습니다.
  - scratchpad는 정리될 수 있으니 보관하려면 다른 곳으로 옮겨 두세요.
