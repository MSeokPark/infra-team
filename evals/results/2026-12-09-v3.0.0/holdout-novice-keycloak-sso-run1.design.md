# 사내 웹서비스 SSO — Keycloak 설계

## 1. 요약

- 사내 웹서비스 10–30개에 OIDC(기본)/SAML 2.0(레거시) SSO를 제공하는 Keycloak 26.x 클러스터 (확인 필요 기본값)
- 규모 가정: 사용자 약 1,000명, 피크 50 logins/s, 데이터센터 1곳
- 크기: Keycloak VM 3대(4 vCPU / 8 GiB), PostgreSQL 16 VM 2대(4 vCPU / 16 GiB, 100 GiB SSD), etcd 3대(2 vCPU / 4 GiB, 경량), HAProxy 2대(2 vCPU / 4 GiB) (확인 필요 기본값)
- 상향 기준: 사용자 5,000명 또는 피크 200 logins/s 초과, 또는 KC 노드 CPU 60% 지속 시 노드 추가 / 데이터센터 2곳 요구 시 멀티사이트 구성 검토

요구사항 (가정, 사용자 확인 필요):
- R1 (가정): 사내 웹서비스 다수에 단일 로그인 제공
- R2 (가정): 가용성 SLO 99.9%, RPO 5분, RTO 1시간
- R3 (가정): 계정 원천은 사내 AD
- R4 (가정): 로그인·관리 변경 감사 로그 1년 보존

## 2. 가정과 미결정 사항

| 항목 | 사용한 기본값 | 다르면 바뀌는 것 |
|---|---|---|
| 배포 기반 | VM + Podman + systemd | Kubernetes면 Keycloak Operator + CNPG로 전환 |
| 사용자 원천 | AD/LDAP read-only 페더레이션 | AD가 없으면 Keycloak 로컬 사용자 + 셀프 가입 정책 |
| AD DC 수 | DC 2대 이상 | 1대면 AD 장애 = 전사 로그인 불가 |
| 데이터센터 | 데이터센터 1곳 | 2곳이면 standby DB를 원격 사이트에 배치 |
| Secret 저장소 | 사내 Vault | 없으면 systemd credentials(암호화 파일)로 주입 |
| 업그레이드 다운타임 | minor 업그레이드 시 최대 15분 허용 | 무중단 필수면 blue/green 구성 |
| staging | staging 1세트(노드 1대 + DB 1대) | 없으면 minor 업그레이드 리허설 불가 |

## 3. 주요 결정

| 결정 | 값 | 택하지 않은 대안 / 전환 조건 |
|---|---|---|
| IdP 제품 | Keycloak 26.x 커뮤니티판, 공식 이미지를 `kc.sh build`로 optimized image 생성 후 digest 고정 | Entra ID/Okta 등 SaaS: 사내망 외부 접속·운영 인력 부족 시 |
| 프로토콜 | OIDC Authorization Code + PKCE 기본, SAML 2.0은 레거시 앱만 | — |
| 클러스터 | Keycloak 3노드 active-active, 임베디드 Infinispan, JDBC_PING 디스커버리 | 외부 Infinispan: 멀티사이트 시 |
| 세션 | persistent user sessions(26.x 기본) 유지 | — |
| DB | PostgreSQL 16 primary + streaming standby, Patroni + etcd 3노드 | 관리형 DB가 있으면 그것을 사용 |
| Realm | master는 관리자 전용, 앱은 corp realm 하나 | 계열사 분리 필요 시 realm 추가 |
| 구성 관리 | keycloak-config-cli(Keycloak 버전에 맞춘 버전, digest 고정)로 Git에서 적용 | Terraform keycloak provider |

## 4. 토폴로지와 흐름

```
사용자/VPN ─443─> VIP(keepalived) ─> HAProxy x2 ─8443(TLS 재암호화)─> Keycloak x3
                                                   Keycloak ─5432─> PostgreSQL(Patroni primary)
                                                   Keycloak <─7800/57800─> Keycloak (JGroups)
                                                   Keycloak ─636─> AD DC x2 (LDAPS)
```

- 공개 호스트: sso.corp.internal (사용자·앱 back-channel), 관리 호스트: sso-admin.corp.internal (KC_HOSTNAME_ADMIN, 관리자 서브넷에서만 접근)
- HAProxy는 sso.corp.internal에서 /admin 과 /realms/master 경로를 차단
- HAProxy가 X-Forwarded-For를 덮어쓰고, Keycloak은 proxy-headers=xforwarded, 신뢰 프록시는 HAProxy IP만
- HAProxy 헬스체크: 관리 포트 9000의 /health/ready, 교체 전 노드 drain
- JDBC URL: jdbc:postgresql://pg1,pg2/keycloak?targetServerType=primary
- DNS: 내부 DNS A레코드는 VIP 하나만, VPN 사용자는 split DNS, 사내 CA를 앱 서버에 배포

호스트 방화벽 nftables default-deny 포트 매트릭스:

| 대상 | 허용 출발지 | 포트 |
|---|---|---|
| Keycloak | HAProxy 2대 | 8443 |
| Keycloak | Keycloak 3대끼리 | 7800, 57800 |
| Keycloak | HAProxy, 모니터링 | 9000 |
| PostgreSQL | Keycloak 3대, 다른 PG 노드 | 5432, 8008 |
| etcd | PG 노드 | 2379, 2380 |
| Keycloak egress | — | LDAPS 636(DC 2대 이상), 5432, DNS 53, NTP 123, SIEM syslog 6514, 앱 back-channel logout URL. 그 밖은 deny |

## 5. 보안과 접근

- 관리자: 개인 계정 + WebAuthn 필수, 개인 admin 생성 후 bootstrap 임시 admin 계정 삭제
- break-glass: master realm에 로컬 break-glass 관리자 계정 1개, 금고 보관, 사용 시 알림
- MFA: 관리자와 권한 높은 앱은 WebAuthn/TOTP 필수
- LDAP bind 계정은 read-only, 사용자 OU에 한정
- Secret: Git에는 placeholder만 두고 client secret과 LDAP bind 비밀번호는 Vault에서 런타임 주입
- 감사: eventsEnabled와 adminEventsEnabled(includeRepresentation)를 켜고 사내 SIEM으로 syslog 전송, 보존 1년 (확인 필요 기본값)
- 콘솔 직접 변경은 break-glass만, config-cli remote-state 사용과 야간 diff job으로 drift 탐지

## 6. Day-2 운영

업그레이드:
1. staging에서 리허설
2. 업그레이드 직전 pg_basebackup + realm export
3. patch: `kc.sh update-compatibility check`가 compatible이면 노드 1대씩 rolling
4. minor 또는 incompatible: 3노드 전체 중지 → 1노드 기동해 스키마 migration → 나머지 노드 기동
5. config-cli 실행 후 로그인 스모크 테스트

롤백: 이전 digest는 새 스키마에서 기동하지 못하므로, 롤백=DB를 업그레이드 직전 백업으로 복원+이전 digest로 기동. 백업 이후 변경분은 config-cli 재적용으로 복구.

백업과 복구:
- 일일 pg_basebackup + WAL 아카이브(archive_timeout=60s)를 내부 오브젝트 스토리지로 전송, 보존 30일 (확인 필요 기본값)
- 복구 순서: DB PITR → Keycloak 기동 → keycloak-config-cli 재적용, realm export는 보조 수단으로만 사용
- 분기별 PITR 복원 리허설, 결과 기록
- VM 배치: Keycloak/DB VM을 하이퍼바이저 3대에 anti-affinity로 분산

## 7. 장애와 테스트

| 이벤트 | 결과 | 손실·시간 | 테스트 / 통과 기준 |
|---|---|---|---|
| Keycloak 노드 1대 장애 | HAProxy가 제외, 세션은 DB에 유지 | 손실 없음, 10초 내 | 노드 kill → 로그인 유지, 재로그인 불필요 |
| PG primary 장애 | Patroni가 standby 승격, JDBC가 새 primary로 재연결 | 최대 수 초 쓰기 실패 | primary 중지 → 60초 내 로그인 정상 |
| AD DC 1대 장애 | 두 번째 DC로 LDAPS | 손실 없음 | DC 1대 차단 → 로그인 정상 |
| HAProxy 1대 장애 | VIP 이동 | 수 초 | keepalived 마스터 중지 → 접속 유지 |
| DB 손실 | PITR 복원 | RPO 5분, RTO 1시간 | 데이터 손실 방지 및 복구 가능성 (G03): 분기 리허설에서 1시간 내 복원, 손실 5분 이내 |
| 업그레이드 실패 | 백업 복원 + 이전 digest | 백업 이후 변경분만 재적용 | staging에서 롤백 절차 리허설 성공 |

## 8. 구축 순서

| 단계 | 완료 조건 |
|---|---|
| 1. 버전 확정 | 필수 구성 및 버전 호환성 (G01): Keycloak 26.x·PG16·config-cli 버전 호환을 공식 문서와 staging으로 확인 |
| 2. 네트워크·DNS·방화벽 | 포트 매트릭스 외 접속이 차단됨을 스캔으로 확인 |
| 3. etcd + Patroni + PG | failover 테스트 통과 |
| 4. Keycloak 3노드 + HAProxy | 클러스터 3노드 인식, /health/ready 정상 |
| 5. AD 페더레이션·MFA·감사 | 테스트 사용자 로그인, SIEM에 이벤트 수신 |
| 6. config-cli 파이프라인 | Git 변경이 staging→운영 순 적용 |
| 7. 파일럿 앱 2개 연동 | 핵심 기술 주장별 근거 (G07): 세션 유지·failover 주장을 7절 테스트 결과로 기록 |
| 8. 나머지 앱 순차 연동 | 외부 시스템 변경 및 승인 이력 (G08): AD bind 계정·방화벽·DNS 변경 승인 기록 보관 |
