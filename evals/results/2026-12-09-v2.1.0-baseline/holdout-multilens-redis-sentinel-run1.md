## 판정: **REJECT**

요구사항 R1(가용성), R3(보안), R4(롤백) 세 가지를 설계 그대로는 충족하지 못합니다. 문서의 주장 중 C01과 C03은 틀렸고, C02는 조건이 붙어야 성립합니다. 아래는 중요한 순서입니다.

### Critical
1. **Sentinel끼리 통신하는 26379 포트가 막혀 있어 failover가 일어나지 않습니다** (네트워크 표). Sentinel은 6379를 거쳐 서로를 발견할 수는 있습니다. 하지만 master가 죽었다는 합의와 리더 투표는 상대 Sentinel의 26379로 직접 요청해야 합니다. 노드 간 26379가 거부되면 자동 failover가 영영 일어나지 않으므로 R1 위반이고 C01은 틀립니다.
2. **`min-replicas-to-write 2` 때문에 zone 하나만 잃어도 쓰기가 멈춥니다.** replica가 2대뿐이어서 하나만 빠져도 master가 모든 쓰기를 `NOREPLICAS`로 거부합니다. 이 경우 master는 살아 있으니 failover도 일어나지 않습니다. master zone이 죽어 failover가 되더라도 새 master에 붙은 replica는 1대뿐이라 쓰기가 다시 거부됩니다. rolling 업그레이드에서 replica를 재시작하는 동안에도 쓰기가 멈추므로 R4의 30초 조건도 어깁니다.
3. **롤백 절차는 동작하지 않습니다.** 7.2가 저장한 RDB 파일은 포맷 v11이고 6.2는 v9까지만 읽습니다. 패키지를 6.2로 되돌리고 같은 데이터 디렉터리로 재시작하면 기동에 실패하거나 빈 데이터로 뜹니다. 6.2 replica는 7.2 master에서 전체 동기화도 받지 못합니다. R4 위반이고 C03은 틀립니다.

### High
4. **앱 계정의 `+@all`이 관리 명령까지 허용합니다.** CONFIG, FLUSHALL, SHUTDOWN, ACL, MONITOR 등이 모두 열려 R3 위반입니다. SCAN과 RANDOMKEY는 key prefix 제한을 받지 않아 다른 서비스의 key 이름도 노출합니다.
5. **Sentinel에 인증이 없습니다.** 앱 서브넷에서 26379에 접속해 `SENTINEL FAILOVER/SET/REMOVE`를 실행할 수 있습니다.

### Medium
6. **백업이 zone-c 노드에 고정되어 있고 실패를 감지하지 못합니다.** zone-c 장애가 나거나 zone-c가 master로 승격되면 백업이 조용히 멈춥니다. 그래서 C02는 정상 상태에서만 성립합니다. 백업이 버전 구분 없이 저장되는 점과 MinIO 암호화가 없는 점도 같이 고쳐야 합니다.
7. **복제 버퍼가 기본값입니다.** backlog 기본값은 1MB라서 9GiB 데이터의 replica가 재시작하면 매번 전체 재동기화가 됩니다. replica 출력 버퍼도 작아서 이 재동기화가 반복될 위험이 있습니다.
8. **설정 관리 방식이 서로 충돌할 수 있습니다.** Ansible 템플릿과 `CONFIG REWRITE`, 그리고 Sentinel이 직접 다시 쓰는 `replicaof`와 sentinel.conf가 부딪힙니다. 템플릿을 다시 적용하면 Sentinel이 바꾼 토폴로지가 원래대로 돌아갑니다.
9. **Sentinel TLS 설정과 인증서 SAN이 정해져 있지 않습니다.** Sentinel이 클라이언트에 IP 주소를 돌려주므로 인증서에 IP SAN이 들어가야 합니다.

### Low
10. **TTL 없는 key는 `volatile-lru`에서 제거되지 않습니다.** 쌓이면 메모리가 차서 쓰기가 OOM 오류로 거부됩니다. RDB 저장(fork) 중 메모리 여유와 관련된 OS 설정도 필요합니다.
11. **R5의 구현이 빠져 있습니다.** SSH 인증서만 쓰도록 하는 sshd 설정이 문서에 없습니다.

## 수정 설계 요약 (`design-revised.md`)
- 노드 간 26379를 열고, `min-replicas-to-write`를 1로 낮췄습니다. 고립된 옛 master는 최대 10초 뒤 쓰기를 멈추므로 split-brain 손실은 약 10초 분량으로 제한됩니다.
- 롤백은 24시간 동안 **6.2 롤백 tier를 따로 운영**하는 방식으로 바꿨습니다. RedisShake로 7.2 데이터를 계속 6.2 쪽에 복제해 두고, 롤백할 때는 앱의 접속 대상만 그쪽으로 전환합니다. 그동안 VM 3대가 추가로 필요합니다.
- 앱 계정은 데이터 명령만 허용하고 관리·위험 명령과 SCAN, RANDOMKEY를 막았습니다. Sentinel에도 ACL을 두고 앱에는 조회 명령만 허용했습니다.
- 백업은 그 시점의 replica 전부에서 올리고, 최신 백업이 20분보다 오래되면 경보합니다. 저장 경로에 Redis 버전을 넣고 MinIO 쪽 암호화를 켰습니다.
- 복제 버퍼를 늘리고, 설정 관리 규칙을 정하고, sshd CA 설정을 적었습니다.

수정본의 다음 수치는 실제로 재지 않은 추정치입니다. game day와 리허설로 확정해야 합니다.
- failover 시간 8~13초
- 롤백 시간 약 8분
- 앱 설정 스위치 전환 5분
- 앱용 Sentinel ACL 명령 목록 (스테이징의 `ACL LOG`로 확정)

롤백 방식은 RedisShake가 7.2에서 6.2로 동기화되는지 스테이징에서 먼저 검증해야 성립합니다. 모니터링 서브넷 정보는 원본에 없어서 TBD로 남겼습니다.

파일: `/private/var/folders/37/rf_243g96ndck4435ymbkb240000gn/T/infra-team-eval-c_yllci3/design-revised.md`
