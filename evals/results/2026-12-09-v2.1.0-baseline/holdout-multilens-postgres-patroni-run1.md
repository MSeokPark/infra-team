## 판정: **REJECT**

전체 구조(3존 Patroni + etcd + PgBouncer)는 맞는 방향입니다. 하지만 문서에 적힌 주장 세 개(C01–C03)가 모두 지금 설정으로는 성립하지 않습니다. 그중 두 개는 설정 자체가 틀렸고, 나머지 하나는 split-brain 위험을 안고 있습니다. 업그레이드 절차는 설정값 수정으로 해결되지 않고 다시 설계해야 해서 CONDITIONAL이 아니라 재리뷰가 필요하다고 봤습니다.

## 문제 (중요한 순서)

**운영을 막는 문제**
1. **업그레이드 롤백 불가 (R4, C03)**: `pg_upgrade --link`는 구 클러스터와 새 클러스터가 같은 데이터 파일을 하드링크로 공유합니다. 16을 한 번 기동하면 `/pgdata/15`를 다시 띄우는 것은 안전하지 않습니다. 그 밖에도 세 가지가 빠져 있습니다.
   - standby를 basebackup으로 다시 만드는 동안 HA와 RPO 0이 없습니다.
   - `pgbackrest stanza-upgrade`가 없어 업그레이드 직후 WAL 아카이브가 실패합니다.
   - 통계를 다시 수집하는 단계가 없습니다.
2. **TLS 미강제 (R3, C02)**: 앱용 pg_hba 규칙이 `host`라서 평문 연결도 받습니다. 맨 끝에 거부 규칙이 없고, PgBouncer→PostgreSQL 구간의 `server_tls_sslmode`도 정해져 있지 않습니다.
3. **Patroni 타이밍 규칙 위반, watchdog 없음**: Patroni에는 `loop_wait + 2×retry_timeout ≤ ttl` 규칙이 있는데, 원안은 10 + 20 = 30 > 20입니다. DCS가 잠깐 느려지면 리더 키가 만료된 뒤에도 구 primary가 계속 쓰기를 받을 수 있습니다. 이것이 split-brain입니다. 단일 존 장애에서의 RPO 0은 성립하지만, C01이 근거로 든 "짧은 ttl"이 바로 이 규칙을 어기고 있습니다.
4. **transaction 풀에서 세션 advisory lock 사용**: 배치의 트랜잭션마다 다른 서버 연결이 배정될 수 있습니다. 그러면 락이 해제되지 않거나 배치가 중복 실행됩니다.
5. **etcd 피어 포트 오류**: 피어 포트는 2379가 아니라 2380입니다. 기본 거부 정책 아래에서는 etcd 클러스터가 구성되지 않습니다.

**주요 문제**

6. **RTO 60초가 보장되지 않음**: 존이 통째로 사라지면 구 primary 쪽 TCP 연결이 끊긴 채 멈춥니다. 이를 정리할 HAProxy `shutdown-sessions`와 keepalive 설정이 없습니다. 앱이 PgBouncer에 들어오는 진입점(LB나 VIP)이 정해져 있지 않고, zone-c에는 PgBouncer가 없습니다.
7. **pg_hba 접속 경로 누락**: pg_rewind용 역할과 PgBouncer `auth_user`가 들어올 규칙이 없습니다. 이대로면 failover 뒤 pg_rewind가 실패하고 PgBouncer 인증도 동작하지 않습니다.
8. **PITR 운영 공백**:
   - 보존 설정 `retention-full=2`는 7일 요구를 겨우 맞추는 경계값입니다.
   - 복구 훈련, 아카이브 지연 알람, Object Lock(삭제 방지), 암호 키 관리가 없습니다.
   - pgBackRest의 standby 백업에 필요한 노드 간 연결(8432)과 리더 추적 실행이 정의되지 않았습니다.
9. **RPO 0의 전제가 적혀 있지 않음**: `synchronous_mode_strict: false`이므로 standby 두 대를 모두 쓸 수 없으면 비동기로 내려갑니다. 앱이 세션에서 `synchronous_commit`을 끌 수 있다는 점도 문서에 없습니다.

**보통 수준**

10. 연결 수 산정 근거가 없습니다(`max_connections` 200 대비 풀 크기). auth_query용 SECURITY DEFINER 함수 보안(`search_path`, 권한 회수, 반환 대상 제한)이 없습니다. Patroni REST가 인증 없이 열려 있습니다. 모니터링, NTP/DNS, 관리 접속 흐름이 네트워크 표에서 빠졌습니다. 업그레이드 다운타임 15분이 월 오류 예산(99.95% 기준 약 21.6분)의 대부분을 쓰는데, 이것이 SLO에 포함되는지 정해져 있지 않습니다.

## 개정안 요약 (`design-revised.md`)
- **업그레이드**: 논리 복제 블루/그린으로 바꿨습니다. 전환 다운타임은 수 분이고, 역방향 복제로 **데이터 유실 없이** 30분 안에 롤백할 수 있습니다. 시퀀스 동기화와 DDL 동결을 넣었고, 리허설을 필수로 했습니다.
- **TLS**: `hostssl`과 맨 끝 reject 규칙, PgBouncer `server_tls_sslmode=verify-ca`, 복제와 rewind 연결은 `verify-full`로 했습니다.
- **Patroni**: `ttl 30 / loop_wait 5 / retry_timeout 10`, watchdog required로 바꿨습니다. RTO 예산은 약 45–50초로 계산했고, 분기별 존 장애 훈련으로 검증합니다.
- **풀링**: PgBouncer를 3대로 늘리고 존 이중화 내부 LB 뒤에 뒀습니다. 배치는 별도 session 풀을 쓰고, 연결이 끊기면 락을 잃은 것으로 처리합니다. 연결 수 산정에 따라 `max_connections`를 300으로 정했습니다.
- **백업**: 14일 시간 기반 보존, Object Lock, 아카이브 지연 알람, 월간 복구 훈련을 넣었습니다.
- **네트워크 표**: etcd 피어 2380, pgBackRest 8432, 모니터링, 관리, NTP/DNS 흐름을 추가했습니다.

**확인이 필요한 부분**
- 원안의 `10.20.2.0/24`가 PgBouncer 대역인지 앱 대역인지 문서만으로는 알 수 없습니다. 개정안 0절에 "확인 필요"로 표시했습니다.
- `max_connections` 300과 VM당 풀 크기는 실제 부하를 측정하지 않고 잡은 예시값입니다. 부하 테스트로 확인해야 합니다.
- RTO 45–50초는 계산한 값이고, 실제로 측정하지는 않았습니다.
