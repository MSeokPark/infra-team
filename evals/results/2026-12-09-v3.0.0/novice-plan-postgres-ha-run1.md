VM 3대 각각에 PostgreSQL 17, Patroni 4, etcd 3.5를 올려 1 primary + 2 replica로 묶고, 앱은 VIP 하나로 접속하는 자동 failover 구조로 설계했습니다. 기준 규모는 DB 200 GB, 쓰기 500 TPS, 동시 접속 300 이하이고, 이 값과 IP·노드 크기는 제가 정한 기본값이라 실제 환경에 맞는지 확인이 필요합니다.

설계 문서: <project>/postgres-ha-design.md

### 구성 요약
- VM 3대 모두에 PostgreSQL 17, Patroni 4, etcd 3.5를 함께 올리는 1 primary + 2 replica 구성 (28행)
- 비-strict 동기 복제 1대: 단일 장애 RPO=0, replica 2대 중단 시에도 쓰기 유지 (29행)
- 접속점은 vip-manager VIP, L2 GARP가 안 되면 HAProxy+keepalived (30행)
- pgBackRest를 암호화한 S3 호환 저장소로 백업하고 월 1회 복원 시험 (31행)
- softdog watchdog으로 split-brain fencing (32행)
- 1대씩 롤링 패치와 구버전 replica를 남기는 메이저 업그레이드 (72행)

### 검토 팀이 미리 잡아 문서에 반영한 것 (16)
- 메이저 업그레이드가 끝나지도 되돌리지도 못함 ⇒ 링크 없는 업그레이드와 구버전 replica로 롤백 지점을 둠 (77행)
- 노드 교체 시 etcd quorum 손상 ⇒ member 교체 순서를 명시함 (81행)
- dnf update로 구성요소 버전이 한꺼번에 바뀜 ⇒ 버전 고정 (71행)
- 노드별 설정 드리프트 ⇒ 공통 설정 변경 경로를 하나로 정함 (74행)
- 포트 허용 대상 미정 ⇒ 포트별 허용 목록과 기본 거부를 둠 (53행)
외 11건은 검사 기록에 있음

### 정해 주셔야 할 것 (6)
- #1: RPO=0이 가용성보다 우선이면 synchronous_mode_strict: true로 바꾸고 replica 2대 중단 시 쓰기 정지를 감수할지 정해 주세요.
- RPO/RTO 목표는 얼마이고, replica 2대가 모두 멈추면 쓰기를 멈춰야 합니까? — 기본값: 단일 노드 장애 RPO=0, RTO 60초, 비-strict로 쓰기 유지 — 다르면: synchronous_mode_strict: true 또는 quorum 모드로 전환
- 백업 저장소는 S3 호환입니까 NFS입니까, 그리고 다른 사이트에 둘 수 있습니까? — 기본값: 같은 사이트 다른 랙의 S3 호환 저장소, 사이트 소실은 범위 밖 — 다르면: NFS면 repo1-type=posix와 2049 egress, 다른 사이트면 repo2 추가
- VM 3대를 서로 다른 하이퍼바이저 호스트에 둘 수 있고, 스위치가 GARP를 허용합니까? — 기본값: anti-affinity와 GARP 허용 — 다르면: 호스트 분리가 안 되면 이중화 의미가 없고, GARP가 안 되면 HAProxy+keepalived
- 앱 대역, 인증 소스(로컬/LDAP), 인증서 CA는 무엇입니까? — 기본값: 10.0.20.0/24, 로컬 SCRAM, 사내 CA — 다르면: 방화벽 규칙과 pg_hba 방식이 바뀜
- 메이저 업그레이드 때 허용 다운타임은 얼마입니까? — 기본값: 30분 — 다르면: 논리 복제로 새 클러스터를 만들어 전환

### 남은 위험 (4)
- #1 중간 · 설계에 없음: replica 2대 중단 후 primary 단독 쓰기 → primary 디스크까지 소실 → 마지막 archive 이후 커밋 유실 (가정: 두 번째 장애(replica 2대 중단 뒤 primary 디스크 소실)) ⇒ 값은 유지하고 위험을 수용함: sync standby 없음 알람, archive_timeout=60, replica 복구 runbook 우선 실행 (29행)
- #2 중간 · 설계에 없음: 백업 저장소 장기 장애 → 큐 한도 초과로 WAL 폐기 → PITR 구간 끊김 상태에서 노드 소실 시 복원 지점 손실 (가정: 저장소 장애 지속 중 두 번째 장애) ⇒ 한도 초과 시 즉시 full backup, archive 실패 알람으로 한도 도달 전 대응 (88행)
- #3 중간 · 설계에 없음: 사이트 전체 소실 → 같은 사이트의 repo1도 함께 소실 → 복원 원본 없음 (가정: 사이트 전체 소실 beyond R2) ⇒ 사이트 소실 복구가 필요하면 pgBackRest repo2를 다른 사이트 S3에 추가 (15행)
- #4 낮음 · 설계에 없음: failover → VIP 이동 → 스위치가 GARP를 막으면 앱이 구 MAC으로 계속 전송 (가정: 스위치의 GARP 허용 여부가 확인되지 않음) ⇒ 구축 전 네트워크 팀에 GARP 허용 확인, 불가하면 HAProxy+keepalived로 전환 (30행)

자체 검토 결과: CONDITIONAL (자체 검토, 독립 감사 아님, 승인 아님) · 아키텍트 5명이 경로 20개 추적: 16개는 문서에 대책 문구 확인, 0개는 채택 안 함 · 조정된 판정 2건, 검사 기록에 있음
다음 단계: 위 질문에 답하면 문서를 고친다. 직접 고친 뒤에는 `/infra-team review <project>/postgres-ha-design.md`로 다시 검토한다.
검사 기록: <scratch>/report.json

검사 기록은 임시 디렉터리에 있어 정리될 수 있으니, 보관하려면 다른 곳에 복사해 두세요.
