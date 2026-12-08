## 결정: **REJECT** (자체 리뷰입니다. 독립 감사를 받지 않았고 승인이 아닙니다)

platform, security, reliability 세 persona가 모두 응답했고 결론이 같았습니다. 개정안에 반영한 변경을 중요한 순서대로 적습니다.

1. **백업을 다른 장애 도메인으로 옮김 (CRITICAL)**: 지금은 pg_dump가 데이터와 같은 디스크에 있어서, 디스크나 VM 하나만 잃어도 데이터와 유일한 백업이 함께 사라집니다. 개정안은 백업을 다른 계정의 immutable object storage에 두고, 암호화하고, WAL 아카이빙으로 PITR이 가능하게 합니다. 월 1회 복원 리허설도 넣었습니다.
2. **업그레이드에 롤백 경로 추가**: 지금은 snapshot 없이 그 자리에서 `apt upgrade`를 실행합니다. 개정안은 PostgreSQL 패키지를 `apt-mark hold`로 고정하고, staging에 먼저 적용하고, 업그레이드 직전에 disk snapshot을 뜨고 최신 백업이 성공했는지 확인합니다. snapshot 복원 런북도 추가했습니다.
3. **RTO 30분의 근거 마련**: 단일 노드는 유지합니다. 새 VM 생성과 백업 복원으로 재구축하는 런북을 두고, 걸린 시간을 실측합니다. 30분을 넘으면 streaming standby를 추가합니다.
4. **보안 통제 명시**: `scram-sha-256`, TLS, API 서브넷만 허용하는 네트워크 규칙, 최소 권한 role, secret manager, audit log를 추가했습니다.
5. **버전 명시**: OS, PostgreSQL minor 버전, 패키지 저장소를 적었습니다. 현재 값은 가정입니다.

## 설계 checks: 0/6 PASS, 3 FAIL, 3 open

**실패한 설계 checks**
- **G04** 롤백: snapshot이 없고 업그레이드를 그 자리에서 해서 되돌릴 지점이 없습니다. 고친 방법은 위 2번입니다.
- **G05** 가용성: 노드가 하나이고 백업도 같은 디스크에 있어서, 디스크를 잃으면 RTO 30분을 지킬 수 없습니다. 고친 방법은 위 1번과 3번입니다.
- **G10** 미해결 위험: R01 CRITICAL 데이터 유실 경로가 열려 있습니다. 고친 방법은 위 1번입니다.

**설계가 이미 실패한 구현 checks**
- **G03** 데이터 유실 방지: 백업이 같은 디스크에 있어 복구할 수 없습니다. 고친 방법은 오프호스트 백업과 PITR, 그리고 복원 리허설입니다.

**아직 판단하지 못한 설계 checks**
- **G02** 최소 권한: 인증, role 권한, secret 통제가 적혀 있지 않습니다. 개정안 "보안" 절에 채웠습니다.
- **G06** 고객 보안 및 네트워크 정책: 네트워크 범위, TLS, 고객 요구가 적혀 있지 않습니다. 개정안에 채웠지만 고객 요구는 확인이 필요합니다.
- **G09** 운영 요구: RPO, 모니터링, on-call이 적혀 있지 않습니다. 개정안은 RPO 15분 이하를 가정하고 모니터링 항목을 추가했습니다.

## 구현 단계에서 확인할 것

G01(버전 호환성), G07(RTO 주장의 근거), G08(변경 승인 이력)은 설계의 빈틈이 아닙니다. 나중에 테스트, 문서, 승인 기록으로 확인할 항목입니다.

## 사용자 답변이 필요한 질문
1. 허용 RPO는 얼마입니까?
2. RTO 30분은 VM이나 디스크 전체를 잃은 경우에도 적용됩니까?
3. OS 배포판과 PostgreSQL 패키지 저장소는 무엇입니까?
4. 고객이나 규제 쪽 보안 요구가 있습니까? (암호화, audit 보존 기간, 접근 허용 네트워크)
5. 이 API의 가용성 SLO와 on-call 책임자는 누구입니까?

## 파일
- 리포트: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-yz0m0wv8/70e68296-5351-4c01-b9f8-e522327c7f63/scratchpad/report.json`
- 앞으로 쓸 설계(개정안): `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-yz0m0wv8/70e68296-5351-4c01-b9f8-e522327c7f63/scratchpad/design-revised.md`

두 파일 모두 임시 scratchpad에 있어서 정리 작업 때 지워질 수 있습니다. 보관하려면 프로젝트로 옮기세요. 원본 `draft.md`는 수정하지 않았습니다.
