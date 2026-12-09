## 판정: **REJECT**

zone 하나만 장애가 나도 쓰기가 멈추는 원인이 두 가지 있습니다. 문서가 내세운 주장 C01과 C03도 성립하지 않습니다. 고칠 수 있는 문제이긴 하지만, 롤백 방식은 다시 설계해야 해서 조건부 승인으로 넘길 수준이 아닙니다.

## 문제 (중요한 순서)

1. **`min-replicas-to-write 2` 때문에 zone 하나만 잃어도 쓰기가 멈춥니다 (R1, R4 위반).** 노드가 3대라 replica는 2대뿐입니다.
   - replica zone이 죽으면 master가 바로 쓰기를 거부합니다.
   - master zone이 죽어도 failover로 올라온 새 master에는 replica가 1대만 남아서 역시 쓰기를 거부합니다.
   - rolling 업그레이드 중 replica를 재시작할 때도 쓰기가 멈춥니다.
   - 값은 1로 둬야 합니다. 0이 아니라 1이어야 분리된 옛 master가 10초 뒤 쓰기를 거부해서 split-brain을 막을 수 있습니다.
2. **노드 사이에 26379 포트를 막아서 failover가 아예 일어나지 않습니다 (C01이 틀림).** Sentinel끼리 서로를 찾는 건 6379로도 됩니다. 하지만 master가 죽었다는 합의(`is-master-down-by-addr`)와 failover 담당 leader 선출은 26379로 직접 통신해야 합니다.
3. **앱 계정 권한이 R3를 위반합니다.**
   - 앱 계정이 `+@all`이라 key prefix 제한과 상관없이 CONFIG, FLUSHALL, SHUTDOWN, REPLICAOF 같은 관리 명령을 실행할 수 있습니다.
   - Sentinel 포트 26379에는 인증이 없습니다. 앱 서브넷 전체가 `SENTINEL FAILOVER/SET/REMOVE`를 보낼 수 있습니다.
4. **롤백이 불가능합니다 (C03이 틀림, R4 위반).**
   - 7.2가 저장한 RDB 파일은 형식 v11이라 6.2가 읽지 못하고 기동에 실패합니다.
   - 6.2 replica는 7.2 master에서 복제를 받을 수 없습니다.
   - 그래서 "기존 데이터 디렉터리를 그대로 쓰는" 롤백은 데이터를 잃지 않고는 실행할 수 없습니다.
5. **메모리 설정에 OOM 위험이 있습니다.**
   - 32GiB VM에 `maxmemory 16gb`면, BGSAVE나 전체 동기화 중 메모리 복사가 최악으로 일어날 때 32GiB를 다 씁니다.
   - `volatile-lru`는 TTL이 없는 키를 비우지 못해서, 그런 키가 쌓이면 쓰기 오류가 납니다.
6. **Ansible이 Sentinel 상태를 덮어쓸 수 있습니다.** 설정 템플릿을 다시 배포하면 Sentinel이 기록한 `replicaof`와 known-replica/known-sentinel 정보가 덮여서 토폴로지가 깨집니다. Ansible이 어떤 관리 계정을 쓰는지도 정해져 있지 않습니다.
7. **백업이 한 노드에 묶여 있고 실패를 알 방법이 없습니다 (C02는 조건부로만 참).**
   - 백업이 zone-c 한 노드에 고정되어 있습니다.
   - 업로드 실패를 알리는 알람이 없어서, cron이 조용히 실패하면 RPO 30분이 깨집니다.
   - 계산상 최악 RPO는 약 13~17분이라 수치 자체는 충족합니다.
8. **R5의 SSH 인증서 설정이 설계에 없습니다.** bastion 방화벽 규칙만 있고, sshd를 어떻게 설정하는지는 빠져 있습니다.
9. **(경미) Sentinel 쪽 설정이 정해져 있지 않습니다.**
   - Sentinel 자체의 TLS 설정(`tls-replication yes` 등)이 없습니다.
   - `failover-timeout`이 기본값 180초입니다. failover 담당 Sentinel 선출이 한 번 실패하면 재시도까지 6분을 기다려야 해서 30초를 넘길 수 있습니다.

## 고친 설계

`design-revised.md`에 고친 설계를 썼습니다. 주요 변경은 다음과 같습니다.

- **쓰기·네트워크:** `min-replicas-to-write 1`로 바꾸고, 노드 사이 26379를 허용했습니다. `failover-timeout`은 10초로 줄였습니다.
- **접근 제어:** 앱 계정은 쓸 수 있는 명령만 나열하는 방식(`-@all +@read +@write ... -@admin -@dangerous`)으로 바꿨습니다. Sentinel에도 ACL을 걸어 앱 계정은 master 조회와 구독만 할 수 있습니다.
- **롤백:** 6.2.14로 된 별도 VM(rollback shadow)을 두고, RedisShake로 7.2의 데이터를 계속 내려받아 둡니다. 롤백할 때는 쓰기를 멈추고 이 VM에서 6.2 노드들을 다시 채웁니다. 예상 시간은 약 11분입니다.
- **메모리:** `maxmemory 14gb`, `allkeys-lru`, `vm.overcommit_memory=1`, THP 끄기.
- **백업:** Sentinel에 물어 정상인 replica를 골라 백업하고, 마지막 업로드가 20분을 넘으면 알람을 보냅니다. `redis-check-rdb`로 파일을 검증하고 SSE로 암호화합니다.
- **기타:** 부트스트랩 이후에는 Ansible 템플릿 재배포를 금지했습니다. sshd 인증서 설정과 TLS 인증서 교체 절차도 넣었습니다.

롤백 11분, failover 30초 이내는 아직 실측하지 않은 추정치입니다. 설계 문서에 승인 전 검증 항목 V1~V6을 넣어 두었습니다. 특히 롤백 리허설(V4)에서 15분 안에 끝나고, RedisShake가 7.2에서 6.2로 데이터를 실제로 옮길 수 있는지 확인해야 합니다. V4가 통과하지 못하면 요구사항 R4 자체를 요구사항 담당자와 다시 협의해야 합니다.
