## 결정: **REJECT** (자체 리뷰이며 독립 감사를 거치지 않았습니다. 승인이 아닙니다)

빠른 리뷰(quick)로 기본 프로필에서 platform 관점 하나만 실행했고, 응답을 받았습니다(1/1). 현재 초안으로는 진행할 수 없습니다. 개정안에서 바꾼 내용을 중요도 순으로 정리합니다.

1. **백업을 다른 저장소로 분리했습니다 (Critical).** 지금은 pg_dump가 데이터와 같은 disk에 있어서, 디스크가 고장 나면 데이터와 백업이 함께 사라집니다. 개정안은 백업을 별도 object storage로 옮기고 WAL archive를 추가합니다. pgBackRest나 wal-g를 쓸 수 있습니다.
2. **업그레이드 전 snapshot을 필수로 했습니다 (High).** snapshot 없이 그 자리에서 `apt upgrade`를 하면 실패했을 때 되돌릴 방법이 없습니다. 개정안은 snapshot을 먼저 찍고, staging에서 검증한 뒤 운영에 적용합니다. 롤백 runbook도 추가했습니다.
3. **패키지 버전을 고정했습니다 (High).** 업그레이드 중 glibc나 ICU가 함께 올라가면 정렬 규칙(collation)이 바뀌어 index가 손상될 수 있습니다. 개정안은 `apt-mark hold`로 버전을 고정하고, OS 업그레이드와 PostgreSQL 업그레이드를 다른 작업 창에서 합니다. 업그레이드 뒤에는 `amcheck`로 검사하고 필요하면 REINDEX를 합니다.
4. **복원 리허설을 추가했습니다 (Medium).** 지금은 복구 목표 30분(RTO)을 지킬 수 있다는 근거가 없습니다. 개정안은 분기마다 복원을 리허설해서 실제 걸리는 시간을 기록합니다.

## 설계 점검 결과: 6개 중 통과 0, 실패 2, 미결 4

**실패한 설계 점검**
- G04: snapshot 없이 그 자리에서 업그레이드해서 롤백 경로가 없습니다. → snapshot, staging 검증, 롤백 runbook으로 해결합니다.
- G10: 백업이 같은 disk에 있는 Critical 위험이 해결되지 않았습니다. → 백업을 object storage로 분리하면 해소됩니다.

**구현 단계 점검이지만 설계에서 이미 실패한 항목**
- G03: 백업이 데이터와 같은 disk에 있습니다. → 백업을 분리하고 WAL archive를 추가합니다.

**미결 설계 점검**
- G02 최소 권한: 접근 제어 모델이 없습니다. → DB 역할과 접속 허용 범위를 정해야 합니다.
- G05 가용성: 단일 노드로 RTO 30분을 지킬 수 있는지 근거가 없습니다. → 리허설로 측정하고, 30분을 넘으면 standby 추가를 검토합니다.
- G06 네트워크 정책: 정해진 내용이 없습니다. → 접근 가능한 네트워크 범위와 TLS 사용 여부를 정해야 합니다.
- G09 운영 요구: RTO 외에 요구사항이 없습니다. → RPO와 데이터 크기를 확정해야 합니다.

## 구현 단계에서 확인할 항목
G01(버전 호환성), G07(기술 주장의 근거), G08(변경 승인 이력)은 설계의 결함이 아닙니다. 구현할 때 테스트, 문서, 승인 기록으로 확인하면 됩니다.

**답해 주시면 개정안을 확정할 수 있는 질문**
- 데이터 크기와 허용 가능한 RPO는 얼마입니까?
- PostgreSQL 패키지는 PGDG 저장소와 배포판 저장소 중 어디서 받습니까? OS 버전은 무엇입니까?
- 접근 제어나 네트워크 정책에 대한 요구사항이 있습니까?

## 파일
- 리포트: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-26zwsq53/74ab3db1-9ab5-47c0-af5c-691353ae5d24/scratchpad/report.json`
- 앞으로 쓸 설계(개정안): `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-26zwsq53/74ab3db1-9ab5-47c0-af5c-691353ae5d24/scratchpad/design-revised.md`

원본 `draft.md`는 수정하지 않았습니다.
