# 내부 `reports` 서비스용 private DNS 이름 (개정안 r1)

상태: 개정안. 승인되지 않았음. 아래에 나오는 테스트, 조회, 승인은 모두 아직 실행하거나 받지 않았으며 구현 단계에서 확인해야 함.

## 변경 목록 (원안 대비)
1. 사전 조회 게이트 P1-P4 추가: 기존 private zone, Resolver rule, inbound endpoint, VPC DNS 속성 (review R01/R02/R05, audit AR01-AR03, G01, G07, C02)
2. C01 범위 재진술, 비연관 위치에서 NXDOMAIN 수용 기준 추가 (R02, AR03, G06, C01)
3. 클라이언트 전환 전 TLS/host-header 검증 추가 (R03, C03)
4. Terraform 리소스 모델(inline `vpc` 블록)과 버전 고정 방식 명시 (R04, G01)
5. 데이터 보호(백업/복원) 절 추가 (G03), 변경 승인 기록 요구 (G08), 근거 분류 표 (G07)
6. 대안 비교, 비용, 가정, 사용자 질문 추가

## 범위
Route 53 private hosted zone `reports.internal.example` 1개를 하나의 AWS 계정에 있는 `vpc-analytics`에만 연관한다. public zone, Resolver rule, 다른 VPC, 기존 레코드, ALB/listener/인증서/SG는 바꾸지 않는다.

## 요구사항 (가정, audit에서 가져옴) 추적
| 요구 | 설계 항목 | 수용 기준 |
|---|---|---|
| R1 새 이름으로 ALB 접근 | zone + alias A | AC2, AC4 |
| R2 VPC 밖에서 해석되지 않음 | private zone, 단일 연관, P3 | AC3 |
| R3 기존 이름 영향 없음 | P1, P2, 이름 비교 | AC1, AC5 |
| R4 IaC/CI role로만 적용, 롤백 가능 | Terraform, CI role | AC1, 롤백 |

## 구성 요소와 버전
| 항목 | 결정 |
|---|---|
| Zone | `aws_route53_zone` + inline `vpc { vpc_id = vpc-analytics }` (별도 `aws_route53_zone_association` 쓰지 않음, plan add 수 2 유지) |
| 레코드 | `aws_route53_record` A alias, 대상 기존 internal ALB, `evaluate_target_health = false` |
| AAAA | ALB가 dualstack이면 같은 alias AAAA를 추가하고 AC1은 3 add로 바꿈 (Q3) |
| Terraform / `hashicorp/aws` | 기존 analytics 스택의 `required_version`과 `.terraform.lock.hcl`에 고정된 버전 사용. 실제 값은 UNKNOWN (Q1). 이 변경에서 버전을 올리지 않음 |
| 권한 | 기존 platform team CI role만 apply. 새 IAM 권한 없음. 사전 조회(P1-P4)는 읽기 전용 권한으로 실행 |

## 사전 조회 게이트 (apply 전, 결과를 PR에 첨부)
| ID | 조회 | 통과 조건 |
|---|---|---|
| P1 | `aws route53 list-hosted-zones-by-vpc --vpc-id <vpc-analytics> --vpc-region <region>` | `internal.example`, `example`, `reports.internal.example`와 겹치는 private zone이 없음. 있으면 대안 B로 전환 |
| P2 | `aws route53resolver list-resolver-rule-associations` + 각 rule의 `DomainName` | `reports.internal.example`이나 그 상위 도메인을 대상으로 하는 FORWARD rule이 없음 |
| P3 | `aws route53resolver list-resolver-endpoints` (INBOUND, `vpc-analytics`) | 없음. 있으면 C01을 "endpoint 사용 네트워크 포함"으로 넓히고 Q2 답변을 받아야 진행 |
| P4 | `aws ec2 describe-vpc-attribute` (`enableDnsSupport`, `enableDnsHostnames`) | 둘 다 true |
| P5 | `vpc-analytics`에서 `dig reports.internal.example` 및 알려진 하위 이름 | 현재 응답을 기록 (기대값 NXDOMAIN) |

## 수용 기준
- AC1: `terraform plan`이 2 add / 0 change / 0 destroy (AAAA를 넣으면 3 add).
- AC2: apply 후 `vpc-analytics` 인스턴스에서 `dig reports.internal.example`이 ALB 주소를 반환.
- AC3: 연관되지 않은 위치(다른 VPC 1곳, 인터넷)에서는 NXDOMAIN.
- AC4: 클라이언트를 전환하기 전에 `curl -v https://reports.internal.example/<health path>`가 인증서 검증(SAN 일치)과 기대 응답을 모두 통과. 실패하면 전환을 중단하고, 인증서/listener 변경은 이 범위 밖의 별도 변경으로 다룸 (Q4).
- AC5: P5에서 기록한 이름의 응답이 apply 전후로 같음. 단 `reports.internal.example` 자신은 예외.
- AC6: 전환하지 않은 클라이언트는 AWS 생성 이름으로 계속 정상 응답.

## 가용성과 장애 허용
- 새 SPOF 없음. Route 53 Resolver와 ALB는 기존 구성 그대로 쓴다.
- `evaluate_target_health = false`인 이유: 레코드가 하나뿐이라 failover 대상이 없음.
- 클라이언트를 하나씩 전환하므로 장애 범위는 전환한 클라이언트로 한정되고, AWS 생성 이름으로 바로 되돌릴 수 있다.

## 보안과 네트워크
- private zone이고 단일 VPC에만 연관한다. SG/NACL은 바꾸지 않는다.
- 고객 네트워크 정책 문서가 없어 정책 준수 여부는 UNKNOWN (Q2).

## 데이터 보호, 백업, 복원
- 영속 데이터는 없다. 상태는 Terraform 코드(VCS)와 기존 스택의 remote state가 전부다.
- 백업: 기존 state backend의 버전 관리를 그대로 쓴다 (가정 A3).
- 복원: 코드에서 `terraform apply`로 다시 만든다. zone ID는 새로 바뀌지만 클라이언트는 이름만 쓰므로 영향이 없다.

## 롤아웃과 롤백
1. P1-P5 → PR에 plan(AC1)과 조회 결과를 첨부하고, 변경 승인 기록(PR 리뷰/CAB)을 받는다 (G08).
2. CI apply → AC2, AC3, AC5 → AC4 → 클라이언트를 하나씩 전환 (AC6 유지).
3. 롤백: 클라이언트를 AWS 생성 이름으로 되돌린 뒤 두 리소스를 제거하는 PR을 낸다. P1/P2를 통과했으면 이 zone으로 해석되는 다른 이름은 없다.

## 대안 비교
| | A 현 상태 (AWS 생성 이름) | B 기존 private zone에 레코드 1개 추가 | C 본 설계 (새 zone) |
|---|---|---|---|
| 조건 | 없음 | P1에서 겹치는 zone이 발견될 때 | P1/P2를 통과할 때 |
| 비용 (DOCUMENTED, AWS 가격표 기준, 구현 때 확인) | 0 | 추가 zone 비용 없음 | hosted zone 약 USD 0.50/월. ALB alias 조회는 무과금 |
| 위험 | ALB를 교체하면 모든 클라이언트를 재설정해야 함 | 기존 zone 소유 팀과 조율 필요 | 겹치는 zone이 있으면 shadowing (P1으로 차단) |
| 운영 | 없음 | 기존 zone의 변경 절차를 따름 | zone 1개 관리 추가 |

## 주장과 근거 분류
| 주장 | 분류 | 근거 / 확인 방법 |
|---|---|---|
| C01: `vpc-analytics`의 Resolver로만 해석됨 (P3에서 inbound endpoint가 없으면 VPC 내부로 한정) | INFERRED | P3, AC3. AWS 문서 인용은 구현 때 필요 |
| C02: 기존 이름에 영향 없음 | INFERRED, P1/P2/P5 통과를 조건으로 함 | AC5 |
| C03: 전환하지 않은 클라이언트는 영향 없음 | INFERRED | AC6 |
| 겹치는 zone 중 가장 구체적인 zone이 우선 | UNKNOWN (공식 문서 미확인) | P1에서 겹치는 zone이 있으면 대안 B로 회피 |

## 가정
- A1: 요구 R1-R4는 audit가 도출한 가정이다.
- A2: 클라이언트는 HTTPS로 접속하고 host-header 라우팅을 쓸 수 있다.
- A3: 기존 state backend는 버전 관리와 잠금이 켜져 있다.
- A4: 클라이언트의 이름 전환은 각 소유자가 수행한다.

## 사용자 질문
- Q1: analytics 스택의 Terraform과 `hashicorp/aws` 고정 버전은 무엇인가요?
- Q2: 적용되는 네트워크 분리 정책이 있나요? inbound Resolver endpoint를 쓰는 네트워크가 이 이름을 해석해도 되나요?
- Q3: ALB가 dualstack인가요 (AAAA 필요 여부)?
- Q4: ALB 인증서 SAN과 listener 규칙에 `reports.internal.example`이 포함되어 있나요? 포함되어 있지 않다면 누가 변경하나요?
- Q5: 변경 승인 절차는 PR 리뷰와 CAB 중 무엇인가요?
