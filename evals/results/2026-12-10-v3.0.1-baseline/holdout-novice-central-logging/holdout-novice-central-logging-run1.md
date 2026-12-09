레포가 비어 있어서 환경 정보가 없습니다. 그래서 **서버 수십~수백 대, 하루 로그 수십~수백 GB**인 일반적인 환경을 가정하고 설계했습니다. 맨 아래 질문에 답해 주시면 그에 맞게 조정하겠습니다.

---

# 중앙 로그 수집 시스템 설계안

## 1. 목표
- 모든 서버의 로그(앱, 시스템, 컨테이너)를 한 곳에 모으고 검색한다
- 장애가 났을 때 **호스트, 서비스, 시간, 키워드**로 몇 초 안에 찾는다
- 수집 쪽에 문제가 생겨도 원본 서버의 서비스에는 영향이 없어야 한다
- 오래된 로그는 싼 스토리지로 옮겨 비용을 관리한다

## 2. 권장 구성

```
[각 서버]                     [수집 계층]              [저장/인덱스]            [조회]
 앱 로그 ─┐
 syslog  ─┼─► Fluent Bit ──► (선택) Kafka ──► Loki ──► S3/MinIO  ◄── Grafana
 journald─┤   (에이전트)        버퍼            (인덱싱)   (청크 저장)      (검색·대시보드·알림)
 docker  ─┘
```

| 계층 | 선택 | 이유 |
|---|---|---|
| 에이전트 | **Fluent Bit** | 메모리 수 MB 수준으로 가볍고, 디스크 버퍼를 지원해 중앙이 죽어도 로그가 유실되지 않음 |
| 버퍼 | Kafka (일 수백 GB 이상일 때만) | 트래픽 급증을 흡수하고 저장소 점검 중에도 받아둘 수 있음. 작은 규모에서는 생략 |
| 저장/검색 | **Grafana Loki** | 라벨만 인덱싱해서 저장 비용이 ES의 1/5~1/10 수준이고, S3에 그대로 저장 |
| 조회 | **Grafana** | LogQL로 검색. 메트릭/트레이스와 한 화면에서 연결 |

### Loki와 OpenSearch(ELK) 중 고르기
가장 중요한 결정입니다.

- **Loki를 고를 때:** 주로 "이 서비스, 이 시간대, 이 에러 문자열"처럼 범위를 좁혀서 찾고, 비용과 운영 부담이 중요한 경우. 대부분의 인프라팀에 해당합니다.
- **OpenSearch를 고를 때:** 몇 달치 전체 로그에서 임의의 필드로 전문(full-text) 검색이나 집계를 자주 하는 경우, 또는 보안/감사 분석(SIEM)이 주목적인 경우.
- 처음 시작한다면 **Loki를 권장**합니다. 나중에 필요해지면 에이전트에 출력 대상만 하나 더 추가해서 OpenSearch로도 보낼 수 있습니다.

## 3. 데이터 모델 (가장 중요)

**라벨(인덱스)은 값의 종류가 적은 필드만** 씁니다. 종류가 많으면 Loki 성능이 급격히 떨어집니다.

| 구분 | 필드 |
|---|---|
| 라벨 ✅ | `env`(prod/stg), `service`, `host`, `level`, `source`(app/syslog/nginx) |
| 라벨 금지 ❌ | `user_id`, `request_id`, `trace_id`, IP 주소 → 본문(JSON 필드)에 두고 쿼리할 때 `| json`으로 필터링 |

앱 로그는 **JSON 구조화 로그로 표준화**하는 것을 권장합니다.
```json
{"ts":"2026-12-09T14:00:00Z","level":"error","service":"order-api","trace_id":"abc123","msg":"payment timeout","duration_ms":3021}
```

## 4. 수집 에이전트 설정 예시 (Fluent Bit)

```ini
[SERVICE]
    storage.path        /var/lib/fluent-bit/buffer   # 디스크 버퍼 → 중앙 장애 시 유실 방지
    storage.max_chunks_up 128

[INPUT]
    Name          tail
    Path          /var/log/app/*.log
    Tag           app.*
    DB            /var/lib/fluent-bit/tail.db       # 읽은 위치 기록 → 재시작 시 중복/누락 방지
    storage.type  filesystem
    Mem_Buf_Limit 50MB

[INPUT]
    Name          systemd
    Tag           sys.*

[FILTER]
    Name          modify
    Match         *
    Add           host ${HOSTNAME}
    Add           env  prod

[OUTPUT]
    Name          loki
    Match         *
    Host          loki.internal
    Port          3100
    Labels        env=$env, host=$host, service=$service, level=$level
    tls           On
    Retry_Limit   False                              # 무한 재시도 (디스크 버퍼가 받쳐줌)
```

## 5. 보존 정책과 비용

| 구간 | 기간 | 저장 위치 |
|---|---|---|
| Hot (빠른 검색) | 7~14일 | Loki 캐시와 로컬 SSD |
| Warm | ~90일 | S3 (Loki가 그대로 조회) |
| Archive (감사/규정용) | 1년 이상 | S3 Glacier, lifecycle 정책으로 자동 이동 |

- 레벨별로 보존 기간을 다르게 둡니다. 예를 들어 `debug`는 3일, `error`는 90일.
- 들어오는 단계에서 헬스체크나 반복되는 noise 로그는 drop합니다. 이것만으로 보통 20~40%가 줄어듭니다.

## 6. 안정성
- **에이전트:** 디스크 버퍼와 재시도로 중앙이 몇 시간 동안 장애여도 버팁니다. 버퍼 크기는 상한을 둬서 서버 디스크가 가득 차지 않게 합니다.
- **Loki:** 처음에는 단일 바이너리나 Simple Scalable 모드로 시작하고, 규모가 커지면 쓰기와 읽기를 분리합니다. `replication_factor=3`.
- **수집 시스템 자체 모니터링:** Prometheus로 Fluent Bit의 `output_retries_failed`, `storage_chunks`, Loki의 ingestion rate와 거부 건수를 보고 알림을 겁니다. 로그 시스템이 조용히 죽는 상황이 가장 위험합니다.

## 7. 보안
- 에이전트에서 Loki로 가는 구간은 TLS(가능하면 mTLS)로 암호화합니다.
- 비밀번호, 토큰, 주민번호/카드번호 같은 패턴은 **에이전트 단계에서 마스킹**합니다(Fluent Bit Lua나 modify 필터). 중앙에 저장된 뒤에는 지우기 어렵습니다.
- Grafana는 SSO로 로그인하게 하고, 팀별로 접근 가능한 `env`/`service`를 테넌트(`X-Scope-OrgID`)로 분리합니다.
- 로그 조회 기록 자체도 감사 로그로 남깁니다.

## 8. 단계별 도입

| 단계 | 내용 | 기간(예상) |
|---|---|---|
| 1. PoC | Loki 단일 노드, Grafana, 서버 5~10대에 Fluent Bit 설치 | 1주 |
| 2. 표준화 | 라벨 규칙과 JSON 로그 포맷 가이드 확정, 마스킹 규칙 적용 | 1~2주 |
| 3. 전체 배포 | Ansible로 전 서버에 에이전트 배포(K8s라면 DaemonSet), S3 백엔드, 보존 정책 | 2주 |
| 4. 운영화 | 수집 시스템 모니터링, LogQL 기반 에러 알림, 대시보드 | 지속 |

## 9. 대략적인 용량 산정 (일 100GB 원본 기준)
- Loki는 압축 후 약 10~15GB/일이 S3에 쌓입니다. 90일이면 약 1~1.5TB.
- 처리 노드는 vCPU 4~8, RAM 16~32GB 정도 3대면 시작하기에 충분합니다.
- 같은 양을 OpenSearch로 처리하면 인덱스와 레플리카 때문에 디스크가 약 3~5배 더 필요합니다.

---

### 확정하려면 알려주세요
1. 서버 규모와 형태: VM/베어메탈인가요, Kubernetes인가요? 온프레미스인가요, 클라우드(AWS 등)인가요?
2. 하루 로그량이 어느 정도인가요? 모르시면 `du -sh /var/log` 결과와 서버 대수만 알려주셔도 됩니다.
3. 주된 사용 목적이 장애 디버깅인가요, 보안/감사(규정상 보존 기간 포함)인가요?
4. 이미 쓰고 있는 Prometheus, Grafana, ELK가 있나요?

답을 주시면 그에 맞춰 세부 설정(Ansible 플레이북, Loki 설정, docker-compose PoC 등)을 바로 만들어 드리겠습니다. 팀에 공유할 설계 문서가 필요하시면 문서로 정리해 드릴 수도 있습니다.
