# Nexus 사내 패키지 저장소 설계 (1단계: 시험 구축)

## 요약

- 플랫폼: 사내망 Linux VM 2대(Ubuntu 22.04 LTS 기본값), Docker Compose. Kubernetes·클라우드·IdP는 가정하지 않음.
- 제품: Sonatype Nexus Repository Community Edition(CE) 3.x, 내장 H2 DB, 파일 blob store.
- 역할: VM1 = Nexus + nginx(TLS 종단, 유일한 진입점), VM2 = 백업 보관소이자 복원 대상.
- 규모 가정(기본값, 확인 필요): 개발자 50명 이하, 컴포넌트 수만 개 이하, 일일 요청 수만 건 이하 → CE 사용량 제한(약 40k 컴포넌트, 100k 요청/일) 안.
- 이 문서가 만드는 단계: **1단계(시험 구축)**. 이중화는 의도적으로 뺌.

## 단계

| 단계 | 구성 | 의도적으로 빼는 것 / 남는 위험 | 다음 단계로 넘어갈 때 |
|---|---|---|---|
| 1단계 시험 구축 | VM1 4 vCPU/8 GB/OS 50 GB + 데이터 300 GB, VM2 2 vCPU/4 GB/400 GB | 대기 서버·자동 전환 없음 → VM1 장애 시 복원까지(목표 8시간) 빌드 중단, 최대 1시간분 업로드 유실 | 팀 빌드가 Nexus에 의존하기 시작할 때 |
| 2단계 운영 | VM2를 4 vCPU/8 GB로 증설해 웜 대기(1시간 주기 복원 리허설), Prometheus 모니터링, VM2 백업을 제3 저장소로 한 번 더 복제 | 자동 장애 조치 없음(CE는 HA 미지원) | 무중단이 필요하거나 CE 제한 근접 |
| 3단계 확장 | Nexus Pro + PostgreSQL + S3 호환 blob store, HA 구성 | 라이선스 비용 | 컴포넌트 40k 또는 요청 100k/일의 70% 도달 |

## 가정과 미결정 사항

| 항목 | 사용한 기본값 | 다르면 바뀌는 것 |
|---|---|---|
| 플랫폼 | VM 2대에 Docker Compose | 사내 K8s가 있으면 Helm 차트 + PVC, 백업은 볼륨 스냅샷 |
| 허용 데이터 유실(RPO, 가정) | 1시간 | 15분이면 백업 주기 단축, 0이면 2단계 공유 스토리지 필요 |
| 복원 목표(RTO, 가정) | 8시간 | 1시간 이하면 2단계 웜 대기를 1단계로 당김 |
| 외부 인터넷 경로 | VM1에서 방화벽 allowlist로 직접 HTTPS | 사내 HTTP 프록시가 있으면 Nexus 설정 > HTTP 프록시 + 프록시 CA를 Nexus truststore에 추가 |
| DNS·내부 CA | 인프라팀이 A 레코드와 인증서 발급 | 내부 CA가 없으면 사설 CA를 새로 만들고 모든 클라이언트에 배포 |
| 사용 포맷 | Maven, PyPI, npm, Docker | 포맷 추가 시 proxy/hosted/group 3종 추가 |

## 주요 결정

| 결정 | 값 | 택하지 않은 대안 / 바꿀 시점 |
|---|---|---|
| 설치 방식 | Docker Compose, 이미지 태그 고정 `sonatype/nexus3:<확인한 최신 3.x 패치 태그>` | tarball + systemd: Docker를 쓸 수 없는 VM일 때 |
| DB | 내장 H2 | PostgreSQL: 3단계, Pro 도입 시 |
| Docker 엔드포인트 | 서브도메인 2개: `docker.<사내도메인>`(pull, docker-group 8082), `docker-push.<사내도메인>`(push, docker-internal 8083) | CE에는 경로 기반 Docker 라우팅과 group push가 없으므로 경로 방식은 쓰지 않음 |
| 백업 방식 | VM2가 VM1에서 끌어오는 pull 방식, VM1은 VM2 접근 권한 없음 | VM1 push: 쓰지 않음(VM1 침해 시 백업 삭제 가능) |
| 백업 주기 | H2 백업 task 매시 정각, VM2 rsync+restic 매시 15분 | RPO가 하루로 충분하면 야간 1회 |
| 설정 관리 | compose, nginx.conf, 저장소 생성 REST 스크립트를 git에 보관 | 수작업: 쓰지 않음(VM 교체 시 재현 불가) |

## 토폴로지와 흐름(1단계)

| 출발 | 도착 | 포트 | 용도 |
|---|---|---|---|
| 사내 클라이언트·CI | VM1 nginx | 443/tcp | `nexus.<사내도메인>`, `docker.<사내도메인>`, `docker-push.<사내도메인>` |
| VM1 nginx | Nexus | 127.0.0.1:8081/8082/8083 | UI·API, Docker pull, Docker push |
| VM1 Nexus | 외부 원격 저장소 | 443/tcp | repo1.maven.org, pypi.org, files.pythonhosted.org, registry.npmjs.org, registry-1.docker.io, auth.docker.io, production.cloudflare.docker.com |
| VM2 | VM1 | 22/tcp | 백업 pull(읽기 전용 계정) |
| 관리 PC | VM1, VM2 | 22/tcp | 관리 CIDR만 |

- 저장소: 포맷별 proxy(외부), hosted(사내 releases/snapshots, docker-internal), group(hosted 먼저, proxy 나중).
- nginx: `client_max_body_size 0;`, `proxy_read_timeout 300s;`, HTTP/1.1.

## 보안과 접근

- Nexus 포트는 모두 127.0.0.1에만 바인드(Docker가 ufw를 우회하므로 0.0.0.0 publish 금지).
- ufw: 443은 사내 CIDR만, 22는 관리 CIDR만 허용.
- 첫 기동 후 admin 비밀번호 변경, `/nexus-data/admin.password` 삭제, anonymous access 끔.
- 역할: 개발자 계정은 group 읽기만, 서비스별 deployer 계정은 해당 hosted에 add/edit만(delete 없음), release 저장소는 redeploy 금지.
- Realm: Docker Bearer Token Realm, npm Bearer Token Realm 활성화.
- 의존성 혼동 차단: 사내 패키지 이름은 npm `@corp/`, PyPI `corp-` 접두어로 통일하고, Routing Rule로 proxy 저장소에서 해당 접두어 요청을 차단.
- 감사: Audit capability 켬, nginx access log와 함께 VM2로 매시 전송해 90일 보관.

| 위험 | 1단계에서 막는 것 | 추가할 것과 단계 |
|---|---|---|
| 사내망 밖 노출 | 443 사내 CIDR만, 내부 포트 localhost 바인드 | 2단계: 접근 로그 경보 |
| deployer 비밀번호 유출 | 서비스별 계정, delete 권한 없음, redeploy 금지 | 2단계: 90일 교체, CI 비밀 저장소 / 3단계: Pro user token |
| 의존성 혼동 | 접두어 규칙 + Routing Rule | 2단계: 신규 proxy 패키지 검토 |
| VM1 침해 후 백업 삭제 | VM2 pull 방식, VM1에 VM2 자격 증명 없음 | 2단계: 제3 저장소 복제 |
| 관리자 계정 탈취 | 강한 비밀번호, 사내망 한정 | 2단계: 사내 LDAP 연동 |

## 사용자·시스템 연결 설정

| 클라이언트 | 설정 |
|---|---|
| 모든 클라이언트 | 내부 CA를 OS trust store에 설치(`update-ca-certificates`) |
| Docker | `/etc/docker/certs.d/docker.<사내도메인>/ca.crt`, `docker login docker-push.<사내도메인>` |
| Maven/Gradle | `settings.xml` mirror → `https://nexus.<사내도메인>/repository/maven-group/`, JVM truststore에 CA 추가 |
| pip | `pip.conf`: `index-url = https://nexus.<사내도메인>/repository/pypi-group/simple`, `cert = <CA 경로>` |
| npm | `.npmrc`: `registry=https://nexus.<사내도메인>/repository/npm-group/`, `cafile=<CA 경로>` |
| CI | deployer 계정을 CI 비밀 변수로 주입 |

## 2일차 운영

- 업그레이드: ① Nexus 백업 task 수동 실행 → ② VM2 pull 완료 확인 → ③ `docker compose down` → ④ /nexus-data LVM 스냅샷 → ⑤ 새 태그로 기동, 마이너 버전은 하나씩 올림.
- 롤백: 이전 태그로 되돌리고 스냅샷을 복원. 스냅샷 이후 업로드는 유실되므로 업그레이드 중에는 배포를 막음.
- 백업 순서: H2 백업 task(매시 정각) 완료 후 VM2가 rsync로 /nexus-data/backup과 blobs를 받고 restic으로 암호화 스냅샷(보관: 48시간 매시, 30일 매일).
- 복원: 새 VM 또는 VM2(4 vCPU/8 GB로 증설)에서 같은 태그로 기동 → H2 백업 복원 → blobs 복원 → Repair - Reconcile component database from blob store task 실행 → DNS A 레코드 전환(TTL 300).
- 정리: cleanup policy(snapshots 30일, docker proxy 90일 미사용 삭제), Compact blob store 주 1회.
- 감시(1단계 최소): cron으로 디스크 80%와 `/service/rest/v1/status` 확인 후 메일.

## 장애와 시험

| 사건 | 일어나는 일 | 유실·시간 | 시험과 합격 기준 |
|---|---|---|---|
| VM1 디스크 유실 | 빌드 중단 | 최대 1시간분 업로드, 복원 8시간 이내 | 데이터 유실 방지 및 복구 가능성: VM2에서 월 1회 복원 후 최근 업로드 확인, 소요 시간 기록 |
| 업그레이드 실패 | 기동 불가 | 스냅샷 이후 쓰기 | 시험 VM에서 업그레이드·롤백 리허설 성공 |
| 외부 저장소 장애 | 캐시된 패키지만 제공 | 없음 | 외부 차단 후 캐시된 패키지 설치 성공 |
| 디스크 가득 참 | 업로드 실패 | 없음 | 80% 메일 수신 확인 |
| 구성 확인 | - | - | 필수 구성 및 버전 호환성: 고정 태그 기동, 4개 포맷 pull/push 성공 |
| 근거 확인 | - | - | 핵심 기술 주장별 근거: CE 제한·Docker connector 동작을 해당 버전 공식 문서로 확인 |
| 외부 변경 | - | - | 외부 시스템 변경 및 승인 이력: DNS, 방화벽 allowlist, 인증서 발급 요청 승인 기록 |

## 1단계 구축 순서

1. DNS A 레코드 3개와 내부 CA 인증서 발급 — `nslookup` 응답 확인.
2. VM1: Docker 설치, /nexus-data 볼륨 마운트, `chown -R 200:200 /nexus-data` — `df`로 확인.
3. 방화벽 egress allowlist, ufw 적용 — 외부 443 허용 확인, 사내 밖에서 443 차단 확인.
4. compose 기동 — `/service/rest/v1/status` 200.
5. admin 변경, anonymous 끔, realm, 역할, 저장소를 git의 REST 스크립트로 생성 — 4개 포맷 pull/push 성공.
6. VM2: 읽기 전용 계정, rsync+restic cron — 첫 스냅샷 생성.
7. 첫 복원 리허설 — 복원본에서 패키지 다운로드 성공.

```yaml
services:
  nexus:
    image: sonatype/nexus3:<확인한 3.x 패치 태그>
    restart: unless-stopped
    environment:
      INSTALL4J_ADD_VM_PARAMS: "-Xms2703m -Xmx2703m -XX:MaxDirectMemorySize=2703m"
    volumes: ["/nexus-data:/nexus-data"]
    ports:
      - "127.0.0.1:8081:8081"
      - "127.0.0.1:8082:8082"
      - "127.0.0.1:8083:8083"
    mem_limit: 6g
    ulimits: {nofile: {soft: 65536, hard: 65536}}
  nginx:
    image: nginx:1.26-alpine
    restart: unless-stopped
    network_mode: host
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./certs:/etc/nginx/certs:ro
```

크기, 주기, 보관 기간, CIDR은 모두 확인이 필요한 기본값입니다.
