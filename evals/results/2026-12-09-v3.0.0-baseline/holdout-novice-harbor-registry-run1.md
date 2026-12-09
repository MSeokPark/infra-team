저장소가 비어 있어서 사내 환경 정보 없이 일반적인 기준으로 정리했습니다. 규모나 인프라 조건(K8s 사용 여부, 클라우드인지 온프레미스인지, 폐쇄망인지)을 알려주시면 더 구체적으로 맞춰 드릴게요.

---

## 1. 배포 방식 선택

| 방식 | 적합한 경우 |
|---|---|
| **Kubernetes + 공식 Helm chart (`goharbor/harbor-helm`)** | 이미 K8s를 운영 중이고 HA가 필요할 때 (권장) |
| Docker Compose (공식 installer) | 소규모, 단일 노드, PoC |

운영용이라면 K8s에 Helm으로 올리고, **상태(DB·Redis·스토리지)는 Harbor 밖으로 빼는 것**이 설계의 핵심입니다.

## 2. 아키텍처 (HA 기준)

```
                 ┌──────────── L7 LB / Ingress (TLS) ────────────┐
                 │        harbor.company.internal                │
                 └───────────────┬───────────────────────────────┘
        ┌──────────┬─────────────┼─────────────┬──────────────┐
      core(x2+)  portal(x2)  registry(x2+)  jobservice(x2)  trivy(x1~2)
        │                        │
        ├── PostgreSQL (외부 HA: Patroni / RDS / CloudNativePG)
        ├── Redis (외부 HA: Sentinel / ElastiCache)
        └── Object Storage (S3 / MinIO / Ceph RGW) ← 이미지 blob
```

- **스토리지**: 이미지 레이어를 PVC(RWO)에 저장하면 registry 컴포넌트를 수평 확장할 수 없습니다. **S3 호환 오브젝트 스토리지를 쓰세요.** 온프레미스라면 MinIO나 Ceph RGW가 무난합니다.
- **DB/Redis**: chart 내장 DB와 Redis는 단일 인스턴스라 장애 지점(SPOF)이 됩니다. 운영 환경에서는 외부 HA 구성을 쓰세요.
- **Redis 주의**: Harbor는 Redis Cluster 모드를 지원하지 않습니다. **Sentinel** 방식으로 구성해야 합니다.

## 3. 네트워크 / TLS

- 사내 CA나 공인 인증서로 TLS를 적용하세요. **insecure registry 설정은 피하는 게 좋습니다.**
- 사내 CA를 쓴다면 모든 노드에 CA를 배포해야 합니다. 대상은 containerd/docker, CI runner, K8s 노드입니다.
- 이미지 push가 크기 때문에 Ingress에서 `proxy-body-size: 0`과 충분한 timeout을 설정하세요.
- 도메인은 하나로 고정하세요(`harbor.company.internal`). 나중에 바꾸면 모든 이미지 참조를 고쳐야 합니다.

## 4. 인증 / 권한

- **OIDC 연동**(Keycloak, Azure AD, Okta 등)을 권장합니다. LDAP도 지원합니다. auth mode는 초기에 정해야 합니다. 사용자가 생긴 뒤에는 바꿀 수 없습니다.
- **프로젝트 구조**: 팀이나 서비스 단위로 프로젝트를 만들고, 그룹 단위로 역할(Project Admin / Maintainer / Developer / Guest)을 매핑하세요.
- **CI/CD**: 개인 계정 대신 **Robot Account**를 프로젝트 단위로 최소 권한만 주어 사용하세요.
- 공용 베이스 이미지(`base/`, `library/`)는 별도 프로젝트로 두고 read-only로 공개하세요.

## 5. 이미지 관리 정책

- **Proxy Cache 프로젝트**: Docker Hub, ghcr.io, quay.io 등을 캐싱하는 프로젝트를 만드세요. rate limit을 피할 수 있고 폐쇄망 대응에도 유리합니다.
  - 예: `harbor.company.internal/dockerhub/library/nginx`
- **Tag Retention**: 예를 들어 "최근 N개 + `release-*` 태그 유지" 같은 규칙을 정하세요.
- **Tag Immutability**: `v*` 같은 릴리스 태그는 덮어쓰지 못하게 막으세요.
- **Garbage Collection**: 주 1회 정도 스케줄을 걸어 두세요. 그래야 retention으로 지운 태그의 실제 용량이 회수됩니다.
- **Quota**: 프로젝트별 스토리지 한도를 두세요.

## 6. 보안 / 공급망

- **Trivy 스캐너**: push할 때 자동 스캔하도록 켜고, 프로젝트 정책에서 "Critical 취약점이 있으면 pull 차단"을 설정하세요.
- **서명 검증**: Cosign으로 서명하고, K8s 쪽에서 Kyverno나 Sigstore policy-controller로 서명을 검증하세요.
- Harbor 관리 UI는 사내망이나 VPN으로만 접근하게 제한하세요.

## 7. 복제 / DR

- 다중 리전이나 DR 사이트가 있다면 Harbor 인스턴스 간 **Replication rule**(push 기반)을 설정하세요.
- **백업 대상**:
  - PostgreSQL: 정기 덤프 또는 PITR
  - 오브젝트 스토리지: 버전 관리 또는 교차 복제
  - Helm values와 Secret: Git에서 관리하고, Secret은 SOPS나 External Secrets로 다루세요.
- 복구 절차는 반드시 한 번 리허설해 두세요.

## 8. 모니터링

- Harbor 자체 metrics를 켜고(`metrics.enabled: true`) Prometheus로 수집하세요. Grafana 대시보드도 있습니다.
- **알람 대상**: 스토리지 사용량, jobservice 큐 적체, GC/복제 실패, 인증서 만료
- audit log를 사내 로그 시스템(Loki, ELK 등)으로 보내세요.

## 9. 사이징 출발점 (중규모, 개발자 ~200명 기준)

- **core/registry/portal**: 각 2 replica, 0.5~1 vCPU / 1~2 GiB
- **PostgreSQL**: 2 vCPU / 4 GiB, HA 2노드
- **Redis Sentinel**: 3노드
- **스토리지**: 초기 1~2 TB. retention과 GC 정책에 따라 크게 달라집니다.

## 10. 도입 순서 제안

1. PoC: 단일 노드 Compose로 OIDC, Proxy Cache, Trivy 기능을 검증합니다.
2. 운영 구성: K8s + 외부 DB/Redis/S3 + TLS로 올리고, values.yaml을 Git으로 관리합니다.
3. 프로젝트와 권한 체계, 그리고 retention·immutability·quota 정책을 확정합니다.
4. CI 파이프라인을 Robot Account로 전환합니다.
5. 노드와 클러스터의 이미지 pull 경로를 Harbor(Proxy Cache 포함)로 전환합니다.
6. 백업/DR 리허설과 모니터링 알람을 구성합니다.

---

**아래 내용을 알려주시면 구체적인 `values.yaml` 초안과 구성도를 만들어 드릴게요.**
- K8s 사용 여부, 클라우드인지 온프레미스인지
- 폐쇄망 여부
- 사용 중인 IdP(AD, Keycloak 등)
- 예상 이미지 수와 용량, DR 필요 여부
