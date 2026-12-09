사내 웹서비스 SSO용 Keycloak 설계안입니다. 저장소가 비어 있어서 사내 환경 정보가 없습니다. 그래서 **일반적인 중소~중견 규모(사용자 수천 명 이하, 연동할 앱 수십 개)를 가정했고**, 환경에 따라 달라지는 부분은 맨 아래 질문으로 정리했습니다.

---

## 1. 전체 구조

```
                 ┌──────────── 사내망 / VPN ─────────────┐
 사용자 브라우저 ─▶│  L7 LB / Ingress (TLS 종료)             │
                 │   ├─ sso.corp.example.com  → Keycloak (공개 엔드포인트)
                 │   └─ sso-admin.corp...     → Keycloak (관리 콘솔, 관리자망만 허용)
                 │                                        │
                 │  Keycloak ×3 (Active-Active)            │
                 │   └─ Infinispan 내장 캐시 클러스터링      │
                 │          │                              │
                 │  PostgreSQL (Primary + Standby, 백업)    │
                 │          │                              │
                 │  AD/LDAP 또는 Google·Entra ID (사용자 원천) │
                 └────────────────────────────────────────┘
   연동 앱: OIDC 지원 앱 → 직접 연동 / 레거시 앱 → SAML / 인증 기능이 없는 앱 → oauth2-proxy
```

- **Keycloak 노드 3대**: 최신 안정 버전(Quarkus 기반)을 씁니다. 버전 26부터 세션이 DB에 저장되므로 노드를 재시작해도 사용자가 로그아웃되지 않습니다. 노드 간 탐색은 기본값인 `jdbc-ping`을 쓰면 별도 설정이 거의 필요 없습니다.
- **DB**: PostgreSQL을 외부 HA 구성으로 둡니다. 내장 H2는 개발용이므로 운영에서는 쓰면 안 됩니다. 매일 백업하고 PITR(시점 복구)을 켜 둡니다.
- **배포 방식**: Kubernetes가 있으면 **Keycloak Operator**를 권장합니다. 없으면 VM 2~3대에 공식 이미지를 docker로 띄우고, 앞에 HAProxy나 Nginx를 둡니다.
- **도메인 분리**: 사용자용 엔드포인트(`/realms/*`)와 관리 콘솔(`/admin`)을 다른 hostname으로 분리하고, 관리 콘솔은 관리자 네트워크에서만 접근하도록 막습니다.

## 2. Realm 설계

| Realm | 용도 |
|---|---|
| `master` | Keycloak 관리자 계정 전용입니다. 앱은 절대 연결하지 않습니다. |
| `corp` (예시) | 임직원 SSO용입니다. 사내 앱 전부를 여기 등록합니다. |
| (필요 시) `partner` | 협력사나 외부 사용자가 생기면 분리합니다. |

**원칙: 사용자 집단 하나에 realm 하나**를 씁니다. 앱마다 realm을 나누면 SSO가 되지 않으니 앱은 **Client** 단위로 나눕니다.

## 3. 사용자 원천(Identity Source)

환경에 따라 아래 셋 중 하나를 고릅니다.
- **AD/LDAP이 있는 경우**: User Federation(LDAP)을 쓰고 읽기 전용 모드로 둡니다. AD 그룹을 Keycloak 그룹에 매핑하고, 비밀번호 검증은 AD에 맡깁니다.
- **Google Workspace나 Entra ID(M365)를 쓰는 경우**: Identity Brokering(OIDC/SAML IdP)을 설정하고 *First Broker Login* 흐름에서 계정을 자동 생성·연결합니다. 이 경우 퇴사자 처리 방식을 따로 정해야 합니다. SCIM이나 주기적 동기화를 검토하세요.
- **둘 다 없는 경우**: Keycloak 자체 사용자 DB를 원천으로 씁니다. 대신 입·퇴사 프로세스를 Keycloak에 연동해야 합니다.

## 4. 앱(Client) 연동 표준

| 앱 유형 | 방식 |
|---|---|
| 서버 사이드 웹앱(Spring, Django, Node 등) | OIDC **Confidential client**, Authorization Code + PKCE |
| SPA(React 등) + API | 프론트는 **Public client + PKCE**, API는 Bearer 토큰 검증(Resource Server). 가능하면 BFF 패턴을 씁니다. |
| SAML만 지원하는 상용 솔루션 | SAML client |
| 인증 기능이 없는 내부 툴(Grafana 구버전, 사내 어드민 등) | 앞단에 **oauth2-proxy**를 둡니다. |
| 서비스 간 호출(배치, 백엔드) | Client Credentials를 쓰고 Service account에 최소 권한만 줍니다. |

공통 규칙:
- Redirect URI는 정확한 주소로 등록합니다. 와일드카드(`*`)는 금지입니다.
- Implicit Flow와 Direct Access Grants(비밀번호 grant)는 끕니다.
- **Back-channel logout URL**을 등록해서 한 곳에서 로그아웃하면 전체가 로그아웃되게 합니다.
- Client 이름 규칙은 `{팀}-{서비스}-{환경}` 형태를 씁니다(예: `infra-grafana-prod`).

## 5. 권한 모델

- **Group**은 조직이나 직무 단위입니다(AD에서 동기화). **Client Role**은 앱별 권한입니다(예: `grafana:admin`, `grafana:viewer`).
- 그룹에 Client Role을 매핑해서, 사람 단위로 권한을 직접 주는 일을 최소화합니다.
- 토큰에는 `groups`와 `resource_access`(해당 앱의 role만)를 넣습니다. **Client Scope**로 앱별로 필요한 claim만 내려보내서 토큰 크기를 줄입니다.
- 세부 인가(어떤 리소스에 접근 가능한지)는 각 앱이 맡습니다. Keycloak Authorization Services는 복잡해서 꼭 필요할 때만 씁니다.

## 6. 세션·토큰 정책 (초기값 제안)

| 항목 | 값 |
|---|---|
| Access Token 수명 | 5분 |
| SSO Session Idle | 8시간 (업무일 기준) |
| SSO Session Max | 10~12시간 |
| Refresh Token | 매 사용 시 재발급(Revoke Refresh Token ON) |
| 서명 알고리즘 | RS256, 키는 주기적으로 교체(교체 기간 동안 이전 키도 함께 유지) |

## 7. 보안

- **MFA**: 처음에는 OTP(Google Authenticator 등)로 시작하고 WebAuthn/Passkey로 넓혀 갑니다. Conditional flow를 써서 관리자 그룹이나 민감한 앱에만 강제하는 식으로 단계적으로 도입할 수 있습니다.
- **Brute Force Detection**을 켭니다. AD 계정 잠금 정책과 충돌하지 않게 임계값을 맞춥니다.
- master realm 관리자는 개인 계정으로 만들고 MFA를 필수로 합니다. 초기 `admin` 계정은 삭제합니다.
- **이벤트 로깅**: Login/Admin 이벤트를 켜고 SIEM이나 로그 시스템(Loki, ELK 등)으로 보냅니다.
- 보안 헤더(CSP, HSTS)를 설정하고, hostname은 `hostname` 옵션으로 고정합니다.

## 8. 운영

- **설정은 코드로 관리(IaC)**: realm, client, role을 **Terraform `keycloak` provider**나 **keycloak-config-cli**로 Git에서 관리합니다. 관리 콘솔에서 직접 수정하는 일은 최소화합니다. 신규 앱 연동 요청도 PR로 받으면 자연스럽게 셀프서비스가 됩니다.
- **모니터링**: management 포트(9000)의 `/metrics`와 `/health/ready`를 Prometheus로 수집합니다. 로그인 실패율, 응답 시간, DB 커넥션 풀이 주요 지표입니다.
- **환경 분리**: dev/stg/prod Keycloak을 따로 둡니다. 최소한 prod는 독립시킵니다.
- **업그레이드**: 메이저 버전은 stg에서 먼저 DB 마이그레이션을 검증한 뒤 prod에 적용하고, 업그레이드 직전에 DB 스냅샷을 남깁니다.
- **테마**: 로그인 화면에 회사 브랜딩을 입힌 커스텀 테마를 적용합니다.

예시 설정(K8s Operator CR 일부):
```yaml
apiVersion: k8s.keycloak.org/v2alpha1
kind: Keycloak
metadata: { name: sso }
spec:
  instances: 3
  db:
    vendor: postgres
    host: pg-sso-primary
    usernameSecret: { name: kc-db, key: username }
    passwordSecret: { name: kc-db, key: password }
  hostname:
    hostname: https://sso.corp.example.com
    admin: https://sso-admin.corp.example.com
  http: { tlsSecret: sso-tls }
  proxy: { headers: xforwarded }
  additionalOptions:
    - { name: metrics-enabled, value: "true" }
    - { name: health-enabled, value: "true" }
```

## 9. 도입 단계

1. **PoC (1~2주)**: 단일 노드로 띄우고 AD 또는 IdP를 연동한 뒤, 내부 툴 1~2개(예: Grafana, GitLab)를 연결합니다.
2. **운영 구축 (2~3주)**: HA 구성, DB 백업, 모니터링, IaC 저장소를 갖추고 MFA를 관리자에게만 적용합니다.
3. **파일럿**: 인프라팀이 쓰는 툴부터 전환하고, 연동 가이드 문서와 샘플 코드를 만듭니다.
4. **확대**: 서비스별로 차례로 전환하고, 기존 로컬 로그인은 유예 기간 뒤에 끕니다.
5. **고도화**: 전사 MFA, Passkey, 퇴사자 자동 차단을 검증합니다.

---

### 확인이 필요한 사항 (답에 따라 설계가 바뀝니다)
1. **사용자 원천**이 무엇인가요? AD/LDAP, Google Workspace, M365 중 어느 쪽이고, 아직 정해진 게 없는지도 알려주세요.
2. **배포 환경**은 K8s, VM, 클라우드 중 어디인가요? 매니지드 DB(RDS 등)를 쓸 수 있나요?
3. **연동 대상 앱 목록**이 있나요? 특히 SAML만 지원하는 상용 솔루션이 있는지 궁금합니다.
4. **외부 접근** 요구가 있나요? 재택 근무나 협력사 계정처럼 사내망 밖에서 접속하는 경우가 있는지요.
5. **규모와 가용성** 요구 수준은 어느 정도인가요? 사용자 수, 그리고 SSO가 장애 나면 전 서비스 로그인이 막히는데 이때 허용 가능한 다운타임이 얼마인지 알려주세요.

위 내용을 팀에서 같이 보고 수정할 설계 문서로 만들어 드릴 수도 있습니다.
