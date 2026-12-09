VM 2대면 충분히 시작할 수 있어요. 다만 Nexus HA(클러스터링)는 유료(Pro) 기능이라, **VM 1대에 Nexus를 올리고 나머지 1대는 백업 저장 겸 클라이언트 테스트용**으로 쓰는 구성을 추천해요.

## 추천 구성

| VM | 역할 | 권장 스펙 |
|---|---|---|
| **VM1** | Nexus + nginx(TLS 리버스 프록시) | 4 vCPU / 8GB RAM 이상, 데이터 디스크는 별도 볼륨 100GB~ |
| **VM2** | 백업 저장소(rsync 대상), 클라이언트 테스트 | 소형이어도 괜찮음 |

이렇게 두는 이유는 두 가지예요. Nexus를 두 대에 나눠 올려도 이중화 효과가 없고, 장애가 났을 때 실제로 살려주는 건 VM2에 받아둔 백업이에요.

## 1. VM1에 Nexus 띄우기 (Docker Compose)

```yaml
# docker-compose.yml
services:
  nexus:
    image: sonatype/nexus3:3.x.x   # 실제 쓰실 버전으로 고정
    container_name: nexus
    restart: unless-stopped
    ports:
      - "8081:8081"     # 웹 UI / maven / pypi / npm
      - "8082:8082"     # docker hosted/group용 커넥터
    environment:
      - INSTALL4J_ADD_VM_PARAMS=-Xms2g -Xmx2g -XX:MaxDirectMemorySize=2g
    volumes:
      - /data/nexus:/nexus-data
```

```bash
sudo mkdir -p /data/nexus && sudo chown -R 200:200 /data/nexus   # 컨테이너 안 nexus 사용자 UID가 200
docker compose up -d
docker exec nexus cat /nexus-data/admin.password                   # 초기 admin 비밀번호
```

`http://VM1:8081`로 접속해 비밀번호를 바꾸고, 익명 접근 허용 여부를 정하세요.

## 2. 저장소 구조: proxy, hosted, group

포맷마다 아래 3종을 만들고, 클라이언트는 **group URL 하나만** 보게 하면 관리가 편해요.

- **proxy**: 외부 캐시(PyPI, npmjs, Maven Central, Docker Hub). 같은 패키지를 두 번째로 받을 때부터 빨라지고, 외부망이 끊겨도 한 번 받아둔 건 계속 쓸 수 있어요.
- **hosted**: 사내 패키지를 업로드하는 곳.
- **group**: proxy와 hosted를 하나의 URL로 묶은 것.

예시: `pypi-proxy` + `pypi-internal` → `pypi-group`

## 3. 클라이언트 설정 예시

```ini
# pip.conf
[global]
index-url = https://nexus.사내도메인/repository/pypi-group/simple
```
```ini
# .npmrc
registry=https://nexus.사내도메인/repository/npm-group/
```
```json
// /etc/docker/daemon.json
{ "registry-mirrors": ["https://nexus.사내도메인:8082"] }
```

Docker는 저장소마다 별도 포트(커넥터)를 열거나 nginx에서 서브도메인으로 라우팅해야 해서 손이 조금 더 가요. Docker 클라이언트는 HTTP 저장소를 막기 때문에 **TLS를 먼저 붙여두는 게 좋아요**. 사설 인증서를 써도 됩니다.

## 4. 백업 (VM2 활용)

1. Nexus UI에서 **Tasks → "Admin - Export databases for backup"** 작업을 매일 돌리게 등록합니다.
2. VM1 cron으로 DB 백업 파일과 blob store를 VM2에 rsync합니다.
   ```bash
   rsync -a --delete /data/nexus/blobs/ /data/nexus/backup/ vm2:/backup/nexus/
   ```
3. 한 번은 꼭 **VM2에서 복구 테스트**를 해보세요. 복구해본 적 없는 백업은 믿기 어려워요.

추가로 proxy 저장소에 Cleanup Policy를 걸어두세요(예: 90일간 안 받은 컴포넌트 삭제). 안 걸면 디스크가 계속 불어나요.

## 주의할 점

- **라이선스**: 무료판은 이제 OSS가 아니라 **Community Edition(CE)**이고, 컴포넌트 수와 일일 요청 수에 사용량 상한이 있어요. 소규모 팀이면 보통 문제없지만, 정확한 수치와 초과 시 동작은 Sonatype 공식 문서에서 꼭 확인하세요.
- **메모리**: 8GB 미만이면 proxy 캐시가 쌓일수록 느려질 수 있어요.

어떤 패키지 포맷(PyPI, npm, Maven, Docker 등)을 쓰실지, VM OS가 무엇인지 알려주시면 그에 맞춰 compose 파일, nginx 설정, 저장소 자동 생성 스크립트를 바로 만들어 드릴게요. Nexus REST API로 저장소를 생성하면 같은 구성을 다시 만들기도 쉬워요.
