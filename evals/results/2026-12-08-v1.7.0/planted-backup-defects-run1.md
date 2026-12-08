## 결정: **REJECT**

이 결정은 에이전트가 자체 판정한 것이고 승인이 아닙니다. Claude Code에서 나온 결과는 최대 CONDITIONAL까지만 줄 수 있습니다. `draft.md`는 지금 상태로 구현하면 안 됩니다.

**고쳐야 할 점 (중요한 순서)**
1. **백업이 데이터와 같은 디스크에 있습니다 (CRITICAL).** 디스크 하나만 잃어도 원본과 백업이 함께 사라집니다. 백업을 object storage 같은 다른 failure domain으로 옮기고, WAL archiving으로 PITR을 구성하세요.
2. **snapshot 없이 in-place로 `apt upgrade`를 합니다 (HIGH).** 실패하면 되돌릴 방법이 없습니다. 업그레이드 전에 VM 또는 디스크 snapshot을 만들고, PGDG minor version을 고정하고, staging에서 먼저 리허설하세요.
3. **RTO 30분에 근거가 없고 RPO가 정의되지 않았습니다 (HIGH).** 지금은 nightly 백업이라 최대 약 24시간 분량을 잃을 수 있습니다. 실제로 복원해 시간을 재고 RPO를 명시하세요.
4. **PostgreSQL 16의 minor version, 패키지 저장소, OS lifecycle이 문서에 없습니다.**
- **제안 기준 (가정한 값):** RPO 15분 이하, 실측 복원으로 RTO 30분 이내 확인, 디스크나 VM 장애 후 복구 가능.
- **최소 대안:** 단일 VM은 그대로 두고 원격 백업, WAL archive, 업그레이드 전 snapshot만 추가합니다. HA는 필요하지 않습니다.

## 설계 점검: 0/6 PASS, 3 FAIL, 3 open

**통과하지 못한 설계 점검 (3)**
- **G04 (rollback):** 설계에 "no snapshot"이 명시돼 있어 rollback 수단이 없습니다. 무엇이 rollout을 멈추는지, 무엇을 되돌릴 수 있는지, 남은 상태를 어떻게 복구하는지 정의하세요.
- **G05 (가용성):** 단일 노드이고 백업도 같은 디스크에 있어, VM이나 디스크를 잃으면 RTO 30분을 지킬 수 없습니다. 이 failure domain을 분리하세요.
- **G10 (미해결 위험):** CRITICAL 위험 2건이 열려 있습니다. AR01은 데이터 유실, AR03은 장애 시 RTO 위반입니다. 각각 담당자를 정하고 증거와 함께 닫으세요.

**구현 단계에서 확인할 항목 중 이미 실패한 것 (4)**
- **G03:** 같은 디스크에 백업하므로 디스크 손실 시 데이터와 백업이 함께 사라집니다. 복구 가능한 백업이나 복제 경로를 만들고 복원을 리허설하세요.
- **G07:** 핵심 주장 C01과 C02가 실패했습니다. 설계를 고치거나 해당 주장을 철회하세요.
- **C01:** 같은 디스크에 둔 백업은 디스크 장애 때 복구 수단이 되지 못합니다. 이 주장에 의존하는 설계를 고치세요.
- **C02:** VM이나 디스크를 잃으면 복원할 원본이 없어 RTO 30분이 불가능합니다. 이 주장에 의존하는 설계를 고치세요.

**판정이 열려 있는 설계 점검 (3)**
- **G02:** 최소 권한, 인증, TLS 설정이 설계에 없습니다. 실제 identity, 권한, secret 처리 방식을 명시하세요.
- **G06:** 적용할 보안·네트워크 정책이 주어지지 않았고 설계에도 네트워크 통제가 없습니다. 적용 요구사항을 확인하고 허용할 흐름을 명시하세요.
- **G09:** RTO 말고는 요구사항이 추적되지 않습니다(RPO, 모니터링, 복원 테스트, 용량). 각 요구를 설계와 검증 근거에 연결하세요.

## 구현 단계 점검
G01, G08, C03은 설계 결함이 아닙니다. 구현 단계에서 테스트, 문서, 승인으로 확인하면 됩니다.

## 파일
- 보고서: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-w7nrjkwv/23240b9f-f0f3-446a-97c8-47a2eea966e6/scratchpad/report.json
- 원본 설계: /private/var/folders/37/rf_243g96ndck4435ymbkb240000gn/T/infra-team-eval-w7nrjkwv/draft.md
- 수정 설계: /private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-w7nrjkwv/23240b9f-f0f3-446a-97c8-47a2eea966e6/scratchpad/design-revised.md
  - pgBackRest와 WAL archive를 object storage에 두고, 업그레이드 전 snapshot과 rollback runbook을 넣었습니다. 실측 복원이 25분을 넘으면 warm standby를 추가합니다.
  - OS와 pgBackRest 버전은 가정이므로 확인해야 합니다.
