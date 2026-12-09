레포가 비어 있어서 현재 인프라는 확인할 수 없었습니다. 그래서 아래 가정을 두고 설계했습니다. 실제 환경과 다른 부분을 알려주시면 그 부분만 고치겠습니다.

**가정:** 서비스는 주로 Kubernetes에서 돌고 클라우드는 AWS입니다. 사내 SSO(OIDC)가 있고, CI는 GitHub Actions나 GitLab CI를 씁니다. 일부 레거시 VM이 남아 있고, 운영 인원은 인프라팀 소수입니다.

---

# HashiCorp Vault 도입 설계

## 1. 목표 / 범위
- **목표:** 코드, 환경변수 파일, CI 변수, K8s Secret 매니페스트에 흩어진 시크릿을 Vault 한 곳에서 관리합니다. 접근은 최소 권한으로 제한하고, 모든 접근을 감사 로그로 남기며, 로테이션을 자동화합니다.
- **범위:** 앱 설정 시크릿(API 키, 토큰), DB 계정, 클라우드 자격증명, 내부 TLS 인증서
- **범위 밖(1차):** 사용자 개인 비밀번호 관리(1Password 같은 도구 영역), 고객 데이터 암호화

## 2. 클러스터 아키텍처

```
          ┌─────────── Internal LB (TLS, 8200) ───────────┐
          │                                                │
   ┌──────▼─────┐      ┌────────────┐      ┌────────────┐
   │ vault-0    │◄────►│ vault-1    │◄────►│ vault-2    │   Raft (Integrated Storage)
   │ AZ-a       │      │ AZ-b       │      │ AZ-c       │   + 필요 시 5노드
   └─────┬──────┘      └─────┬──────┘      └─────┬──────┘
         └───────── Auto-unseal: AWS KMS ────────┘
         Audit log → Fluent Bit → SIEM/로그 저장소
         Raft snapshot (매시간) → S3 (버전관리 + Object Lock)
```

| 항목 | 결정 | 이유 |
|---|---|---|
| 스토리지 | Integrated Storage (Raft) | Consul 같은 외부 의존이 없어 운영이 단순합니다 |
| 노드 수 | 3노드, AZ 분산 (규모가 커지면 5노드) | 노드 1대 장애까지 견딥니다 |
| Unseal | AWS KMS auto-unseal (온프레미스면 HSM 또는 Transit unseal) | 재시작할 때 사람이 개입하지 않아도 됩니다 |
| 배포 위치 | 별도 전용 K8s 클러스터 또는 전용 VM/ASG | 앱 클러스터 장애가 Vault로 번지지 않게 하고, 앱 클러스터와 Vault가 서로를 기다려 아무것도 못 뜨는 상황을 막습니다 |
| 네트워크 | 내부망 전용, 모든 구간 TLS | |
| 에디션 | Community로 시작 | 리전 간 DR 복제, Namespaces, Sentinel이 필요해지면 Enterprise를 검토합니다 |

> **라이선스 참고:** Vault는 2023년부터 BSL 라이선스입니다. 사내 용도로 쓰는 것은 문제가 없습니다. MPL 라이선스를 고수해야 한다면 호환 포크인 **OpenBao**가 대안이고, 아래 설계는 OpenBao에도 거의 그대로 적용됩니다.

## 3. 시크릿 엔진 / 경로 설계

**환경별로 마운트를 분리합니다.** 정책을 실수로 잘못 써도 운영(prod) 시크릿이 노출되지 않게 하기 위해서입니다.

```
kv-prod/                 # KV v2
kv-stg/
kv-dev/
  └─ <team>/<service>/<name>      예: kv-prod/payment/order-api/stripe
database-prod/           # 동적 DB 계정 (PostgreSQL/MySQL)
aws-prod/                # 동적 AWS 자격증명 (STS assume role)
pki-int/                 # 내부 TLS용 중간 CA (루트 CA는 오프라인)
transit/                 # 앱 레벨 암복호화 (Encryption as a Service)
```

**우선순위**
1. **KV v2:** 기존 정적 시크릿 이관
2. **Database 동적 시크릿:** TTL 1시간~24시간짜리 계정을 서비스별로 자동 발급합니다. 공유 DB 계정을 없애는 효과가 가장 큽니다
3. **PKI:** cert-manager의 Vault issuer와 연동합니다
4. **AWS / Transit:** 필요에 따라 추가

## 4. 인증(Auth) 설계

| 주체 | Auth Method | 매핑 |
|---|---|---|
| 사람 (개발자/운영자) | **OIDC** (사내 SSO) | IdP 그룹 → Vault identity group → 정책 |
| K8s 워크로드 | **Kubernetes auth** (클러스터별 mount) | `namespace + serviceaccount` → role |
| CI/CD | **JWT/OIDC** (GitHub/GitLab OIDC 토큰) | `repo`, `ref`, `environment` claim으로 제한 (예: prod 시크릿은 main 브랜치 + production environment에서만) |
| 레거시 VM | **AWS IAM auth** (안 되면 AppRole) | IAM role / instance profile |

원칙은 다음과 같습니다.
- **장기 토큰은 발급하지 않습니다.** 모든 토큰에 짧은 TTL을 걸고 갱신하는 방식으로 씁니다.
- root token은 초기 셋업이 끝나면 즉시 revoke합니다. 이후 필요할 때만 recovery key로 다시 생성합니다(break-glass 절차).

## 5. 정책(Policy) 설계

정책은 팀·서비스 단위로 만들고, 사람과 워크로드의 정책을 분리합니다.

```hcl
# policy: svc-payment-order-api-prod  (워크로드: 자기 경로 읽기만)
path "kv-prod/data/payment/order-api/*" {
  capabilities = ["read"]
}
path "database-prod/creds/order-api" {
  capabilities = ["read"]
}
```

```hcl
# policy: team-payment-dev  (사람: stg/dev는 관리, prod는 메타데이터만 조회)
path "kv-stg/data/payment/*"     { capabilities = ["create","read","update","delete","list"] }
path "kv-dev/data/payment/*"     { capabilities = ["create","read","update","delete","list"] }
path "kv-prod/metadata/payment/*" { capabilities = ["list","read"] }
# prod 값 쓰기는 team-payment-prod-writer 그룹(소수)만
```

| 역할 | 권한 |
|---|---|
| `vault-admin` | sys 관리. 인프라팀 2~3명만 갖고, 사용할 때마다 알림이 갑니다 |
| `team-<x>-dev` | 자기 팀의 stg/dev 경로 관리 |
| `team-<x>-prod-writer` | 자기 팀의 prod 경로 쓰기 |
| `svc-<x>-<env>` | 서비스 하나의 읽기 전용 권한 |

팀이 많아지면 경로에 identity 메타데이터를 넣는 **templated policy**(`{{identity.entity.aliases...}}`)로 정책 수를 줄일 수 있습니다.

## 6. 앱에 시크릿을 전달하는 방식

| 방식 | 장점 | 단점 | 권장 대상 |
|---|---|---|---|
| **Vault Secrets Operator (VSO)** | 기존 앱을 수정할 필요가 없습니다(K8s Secret, env 그대로). 시크릿이 바뀌면 rollout restart를 자동으로 해 줍니다 | K8s Secret(etcd)에 값이 남습니다 | **기본값** |
| Vault Agent Injector | 파일로 주입하고 K8s Secret이 생기지 않습니다. 템플릿을 쓸 수 있습니다 | 사이드카만큼 리소스가 더 들고 설정이 복잡합니다 | 보안 요구가 높은 서비스 |
| Vault SDK 직접 호출 | 가장 유연합니다 | 앱 코드를 고쳐야 합니다 | Transit 사용 등 특수한 경우 |

VSO를 기본으로 쓴다면 **etcd encryption at rest를 반드시 켜고**, K8s Secret에 대한 RBAC도 함께 조여야 합니다.

```yaml
apiVersion: secrets.hashicorp.com/v1beta1
kind: VaultStaticSecret
metadata:
  name: order-api
  namespace: payment
spec:
  vaultAuthRef: payment-auth        # k8s auth role: svc-payment-order-api-prod
  mount: kv-prod
  type: kv-v2
  path: payment/order-api/app
  refreshAfter: 60s
  destination:
    name: order-api-secrets
    create: true
  rolloutRestartTargets:
    - kind: Deployment
      name: order-api
```

동적 DB 계정은 `VaultDynamicSecret` 리소스로 받습니다. lease가 만료되기 전에 VSO가 갱신하고 재시작까지 처리합니다.

## 7. 설정은 코드로 관리 (IaC)

- Vault의 설정(mount, auth, policy, role)은 **전부 Terraform(vault provider)** 으로 관리합니다. 별도 `vault-config` 레포를 두고 PR 리뷰를 거친 뒤 CI에서 apply합니다.
- UI/CLI에서 설정을 직접 바꾸는 것은 금지합니다. 시크릿 **값**만 사람이 UI/CLI로 넣습니다.
- 팀 온보딩은 Terraform 모듈 하나로 처리합니다.

```hcl
module "team_payment" {
  source   = "./modules/team"
  name     = "payment"
  oidc_group = "eng-payment"
  services = {
    "order-api" = { k8s_namespace = "payment", k8s_sa = "order-api", db_role = true }
  }
}
```

## 8. 운영

| 영역 | 내용 |
|---|---|
| **Unseal/Recovery key** | Shamir 5개 중 3개로 복구합니다. 키는 PGP로 암호화해 보관자 5명에게 나눠 주고, 분기마다 보관 상태를 점검합니다 |
| **백업** | Raft snapshot을 매시간 S3에 올립니다(Object Lock 적용, 30일 보관). **분기마다 복구 리허설**을 합니다 |
| **감사 로그** | file audit device 2개 이상을 둡니다. audit device가 모두 실패하면 Vault가 요청을 거부하기 때문입니다. 로그는 SIEM으로 보내고 root/sys 경로 접근 시 알림을 보냅니다 |
| **모니터링** | Prometheus telemetry로 seal 상태, leader 변경, 요청 지연, lease 개수, 토큰 생성률을 봅니다 |
| **업그레이드** | stg Vault에서 먼저 올리고, standby 노드부터 rolling 방식으로 진행하며 leader는 마지막에 올립니다 |
| **DR** | 1차는 snapshot에서 복구합니다(RTO 1시간 목표). 더 짧은 RTO가 필요하면 Enterprise DR replication을 검토합니다 |
| **장애 영향 완화** | VSO가 만든 K8s Secret은 Vault 장애 중에도 남아 있어서 기존 Pod는 계속 동작합니다. 동적 시크릿은 TTL을 너무 짧게 잡지 않습니다 |

## 9. 단계별 도입 계획

| 단계 | 기간(예상) | 내용 | 완료 기준 |
|---|---|---|---|
| **0. PoC** | 2주 | dev 클러스터에 단일 노드를 띄우고 OIDC, K8s auth, VSO를 검증합니다 | 샘플 서비스 1개가 Vault에서 시크릿을 받아 동작 |
| **1. 기반 구축** | 3~4주 | 운영 HA 클러스터, KMS unseal, Terraform 레포, 감사 로그, 백업, 모니터링 | 복구 리허설 성공 |
| **2. 파일럿** | 3~4주 | 팀 1~2개의 stg→prod KV를 이관하고 CI OIDC를 연동합니다. 운영 가이드를 작성합니다 | 파일럿 서비스의 prod 시크릿이 Vault 외부에 남아 있지 않음 |
| **3. 전사 확산** | 분기 단위 | 팀별로 온보딩합니다. 기존 시크릿은 **이관할 때 함께 로테이션**합니다(이미 노출됐다고 간주). gitleaks 등으로 레포를 스캔합니다 | 신규 서비스는 Vault만 사용 |
| **4. 고도화** | 이후 | DB 동적 시크릿, PKI/cert-manager, Transit | 공유 DB 계정 제거 |

## 10. 결정이 필요한 사항
1. **인프라 환경:** 클라우드가 무엇인지, 온프레미스 비중이 얼마나 되는지. unseal 방식과 배포 위치가 여기에 달려 있습니다.
2. **Vault vs OpenBao, Community vs Enterprise:** 라이선스 정책과 DR 요구 수준에 따라 정합니다.
3. **K8s Secret 허용 여부:** 허용하면 VSO를 기본으로 쓰고, 허용하지 않으면 Agent Injector나 CSI를 씁니다.
4. **사내 IdP 종류와 그룹 체계:** Okta, Google Workspace, Keycloak, Azure AD 중 무엇인지에 따라 정책을 어떻게 매핑할지가 정해집니다.
5. **운영 주체와 SLA:** Vault가 장애 나면 배포 전체가 멈추기 때문에 온콜 체계가 필요합니다.

---

1~5번에 답해 주시면 그에 맞게 설계를 구체화하겠습니다. 다음 단계로 Terraform 모듈 골격이나 PoC용 Helm values를 레포에 만들어 드릴 수도 있습니다. 팀과 공유하고 리뷰받을 문서가 필요하면 Claude Docs 문서로도 정리해 드릴게요.
