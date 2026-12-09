이 변경은 작고 롤백도 분명해서, 이벤트 하나로 바로 장애가 나는 경로는 찾지 못했습니다. 이번 검토는 quick 모드라 제가 혼자 모든 관점을 본 자체 검토이고, 독립 감사나 승인이 아닙니다. 가장 중요한 수정은 적용 전에 `vpc-analytics`에 `internal.example`을 덮는 private zone이나 Resolver rule이 없는지 확인하는 것입니다. 이것이 확인되지 않으면 C02("기존 이름에 영향 없음")가 성립하지 않습니다. 그런 zone이나 rule이 이미 있으면 더 구체적인 새 zone이 그 아래 `reports` 하위 이름을 가려서, 그 이름들이 응답 없음(NXDOMAIN)이 됩니다.

개정본: <project>/change-revised.md

**CONDITIONAL: 사건 하나로 바로 깨지는 문제는 없음, 아래 항목을 정리한 뒤 진행** (자체 검토, 독립 감사 아님, 승인 아님)

### 그다음 고칠 것 (2)
| # | 원문 | 무엇이 깨지나 | 고칠 내용 | 개정본 |
|---|---|---|---|---|
| 1 | 22행 `The change cannot affect any existing name…` | 중간 · 설계에 없음: 기존 상위 도메인 zone이나 forwarding rule이 있으면 더 구체적인 새 zone이 하위 이름을 가려 NXDOMAIN이 된다. (가정: vpc-analytics에 internal.example을 덮는 private zone 또는 Resolver forwarding rule이 이미 연결되어 있음) | 적용 전 VPC에 연결된 zone과 Resolver rule을 조회해 상위 도메인 항목이 없음을 확인하고, 있으면 하위 이름을 먼저 옮긴다. | 19행 |
| 2 | 7행 `The ALB, its listeners and security groups…` | 중간 · 설계에 없음: HTTPS 클라이언트가 새 이름으로 전환하면 인증서에 이름이 없어 TLS 검증이 실패하고 그 클라이언트가 중단된다. (가정: ALB에 HTTPS 리스너가 있고 인증서 SAN에 reports.internal.example이 없거나 Host 헤더 기반 규칙이 있음) | 첫 전환 전 인증서 SAN과 Host 규칙에 새 이름이 포함됐는지 확인하고, 없으면 인증서 추가를 먼저 한다. | 24행 |

### 설계에 빠진 것 (1)
- #3 중간 · 설계에 없음: VPC의 DNS 지원 속성이 꺼져 있으면 private zone이 응답하지 않아 새 이름이 해석되지 않는다. (가정: vpc-analytics의 enableDnsSupport 또는 enableDnsHostnames가 false) ⇒ 적용 전 두 VPC DNS 속성이 true인지 확인하는 단계를 추가한다. (20행)

### 아직 확인되지 않은 것 (1)
- 필수 가용성 및 장애 허용 요구: 가용성 목표가 명시되지 않았다.

### 요구사항: 원안과 개정본
| 요구사항 | 원안 | 개정본 |
|---|---|---|
| C01 The name resolves only inside… | 충족, 10행 | 유지, 21행 |
| C02 The change cannot affect any existing… | 설계에 없음 | — |
| C03 Clients that have not switched keep… | 충족, 13행 | 유지, 25행 |

### 일부러 그대로 둔 것 (3)
- 11행: 단일 ALB alias라 대체 대상이 없어 상태 평가가 가용성을 높이지 못한다.
- 16행: plan 결과를 정확한 기대값과 비교하는 게이트라 의도치 않은 변경을 적용 전에 막는다.
- 13행: 기존 이름을 유지한 채 점진 전환하므로 문제가 생겨도 해당 클라이언트만 되돌리면 된다.

### 구축할 때 확인할 것
필수 구성 및 버전 호환성, 데이터 유실 방지 및 복구 가능성, 핵심 기술 주장별 근거, 외부 시스템 변경 및 승인 이력: 설계 결함이 아니라 시험, 문서, 승인으로 확인할 항목; 모두 문서의 검증 표에 행이 있음.

### 정해 주셔야 할 것 (2)
- reports 서비스 클라이언트가 HTTPS로 접속합니까, 그렇다면 현재 ALB 인증서의 SAN 목록은 무엇입니까? — 기본값: HTTPS일 수 있다고 보고 전환 전 인증서 확인 단계를 추가했다. — 다르면: HTTP만 쓰면 인증서 확인 단계는 Host 규칙 확인만 남기고 줄일 수 있다.
- vpc-analytics에 온프레미스나 다른 계정과 공유되는 internal.example 관련 zone 또는 Resolver rule이 있습니까? — 기본값: 없다고 가정하되 적용 전 조회로 확인하게 했다. — 다르면: 있으면 그 아래 reports 하위 이름을 새 zone으로 옮기는 작업이 범위에 들어온다.

총괄 혼자 모든 관점 검토 · 설계 점검 6개: 통과 4, 실패 0, 미정 2 · 개정본: 지적 3건 중 3건 수정 문구 있음, 원문 18줄 중 18줄 유지
