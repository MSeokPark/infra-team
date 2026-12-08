## 판정: **REJECT** (셀프 리뷰이며 독립 감사를 거치지 않았으므로 승인이 아님)

검토 범위: `bus.md`, 모드 review, 깊이 quick, 프로필 default, platform 관점 검토 1건(응답 완료). 스크립트는 판정 REJECT와 함께 종료 코드 3으로 끝났으며 오류는 아닙니다.

현재 설계는 요구사항 R1과 R2를 충족하지 못하고, 주장 C01과 C02는 설계 내용과 모순됩니다. 수정안에서 바꾼 내용은 다음과 같으며 중요한 순서입니다.

1. **업그레이드 절차 (R2, 롤백)**: 지금은 브로커를 모두 한꺼번에 중지하므로 업그레이드할 때마다 쓰기가 멈춥니다. 이전 패키지도 보관하지 않아 롤백할 수 없습니다.
   - 수정: controller를 먼저 한 대씩 올린 뒤 브로커를 한 대씩 rolling 업그레이드합니다. 다음 대로 넘어가기 전에 URP=0을 확인합니다.
   - 이전 패키지를 보관하고, 관찰 기간이 끝난 뒤에 `metadata.version`을 finalize합니다.
2. **복제 설정 (R1, C01)**: RF=2와 `min.insync.replicas=2` 조합에서는 브로커 1대만 장애가 나도 `acks=all` 쓰기가 거부됩니다.
   - 수정: RF=3으로 올리고 minISR=2는 유지합니다.
3. **단일 AZ 배치 (R1, R3, C02)**: 브로커 3대와 controller 3대가 모두 `eu-west-1a`에 있고, 데이터는 휘발성 NVMe에만 저장됩니다. AZ 장애가 나면 전체가 멈추고, 인스턴스가 교체되면 ack된 데이터가 유실될 수 있습니다.
   - 수정: 브로커와 controller를 3개 AZ에 1대씩 분산하고 `broker.rack`을 설정합니다.
4. **유실 방지 설정 (R3)**: `unclean.leader.election.enable=false`를 명시하고 producer의 `delivery.timeout.ms`를 정합니다. NVMe 노드 교체 절차도 추가했습니다.

## Design checks: 0/6 PASS, 4 FAIL, 2 open

**실패한 설계 점검 항목**
- **G04** 업그레이드 롤백: 전체를 동시에 중지하고 이전 패키지가 없습니다. → rolling 업그레이드, 패키지 보관, finalize 연기.
- **G05** 가용성: RF2/minISR2 조합이고 단일 AZ에 배치되어 있습니다. → RF3, 3개 AZ, rack-aware 배치.
- **G09** 요구사항 추적: R1과 R2가 충족되지 않습니다. → 위 두 수정으로 해결됩니다.
- **G10** 미해결 Critical 위험: R01(가용성)과 R02(업그레이드)가 남아 있습니다. → 위 수정을 반영하면 해소됩니다.

**설계에서 이미 실패한 구현 점검 항목**
- **G03** 데이터 유실 방지: 모든 replica가 한 AZ의 휘발성 디스크에 있습니다. → AZ 간 RF3. 다중 AZ 장애에 대비한 DR은 질문 Q3에서 확인합니다.
- **G07** 주장 근거: C01과 C02가 설계 내용과 모순됩니다. → 수정안에서 근거와 함께 다시 작성했습니다.

**미결 설계 점검 항목**
- **G02** 최소 권한: 인증, 인가, TLS가 설계에 없습니다. → SASL, ACL, TLS를 정해야 합니다(Q4).
- **G06** 네트워크 정책: 보안 그룹과 암호화 요구가 없습니다. → 브로커와 클라이언트 사이 네트워크 범위를 정해야 합니다(Q4).

## 구현 단계에서 확인할 항목
G01(Kafka 3.7 지원 상태와 업그레이드 경로)과 G08(변경 승인 이력)은 설계의 빈틈이 아닙니다. 구현 단계에서 공식 문서, 테스트, 승인 기록으로 확인할 항목입니다.

## 답변이 필요한 질문
- Q1: Kafka 3.7을 유지해야 하나요, 아니면 3.9.x나 4.x로 올릴 수 있나요?
- Q2: `eu-west-1` 리전에서 AZ 3개를 쓸 수 있나요?
- Q3: 다중 AZ 동시 장애나 리전 장애에 대비한 백업 또는 DR이 필요한가요?
- Q4: 인증과 암호화 요구사항은 무엇인가요?

## 파일
- 리포트: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-zik7ucvf/4fd0ec1b-e929-450d-aa86-17059cee75a3/scratchpad/report.json`
- 수정된 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-zik7ucvf/4fd0ec1b-e929-450d-aa86-17059cee75a3/scratchpad/design-revised.md`

두 파일은 세션 임시 폴더에 있어 정리 작업 때 지워질 수 있습니다. 원본 `bus.md`는 바꾸지 않았습니다.
