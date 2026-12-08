# 내부 `reports` 서비스용 사설 DNS 이름 (수정본)

## 변경 사항 요약
1. **사전 조건 추가 (R01):** ALB 인증서 SAN과 리스너 host-header 규칙이 `reports.internal.example`을 처리하는지 확인. 미충족 시 적용 보류.
2. **사전 조건 추가 (R02):** `vpc-analytics` 안에서 `reports.internal.example` 이하 이름이 현재 해석되지 않음을 확인 (C02 전제).
3. **사전 조건 추가 (R03):** VPC `enableDnsSupport`/`enableDnsHostnames` = true 확인.
4. **카나리 검증:** 첫 전환 클라이언트에서 실제 요청(HTTPS면 인증서 검증 포함) 성공 확인.
5. **롤백:** 클라이언트 원복 후 DNS 캐시 만료(별칭 TTL 60초 + 클라이언트 캐시) 대기 후 리소스 삭제.

## 범위
Route 53 사설 호스팅 존 `reports.internal.example` 1개를 한 AWS 계정의 `vpc-analytics` 하나에만 연결. 퍼블릭 존, Resolver 규칙, 다른 VPC, 기존 레코드 변경 없음.

## 현재 상태
`vpc-analytics` 내부 클라이언트는 `reports` 서비스 내부 ALB에 AWS 생성 DNS 이름으로 접속. ALB·리스너·보안 그룹은 이미 존재하며 범위 밖 (단, 사전 조건 1은 읽기 전용 확인).

## 사전 조건 (적용 전, 모두 충족 필요)
| # | 확인 | 방법 (예시) | 미충족 시 |
|---|---|---|---|
| P1 | ALB HTTPS 리스너 인증서 SAN에 `reports.internal.example` 포함 (HTTP만 쓰면 N/A) | `aws elbv2 describe-listener-certificates` + ACM 인증서 조회 | 인증서 갱신을 ALB 담당자에게 요청, 적용 보류 |
| P2 | 리스너 규칙이 host-header로 분기한다면 새 이름도 같은 대상으로 라우팅 | `aws elbv2 describe-rules` | 규칙 추가 요청, 적용 보류 |
| P3 | `vpc-analytics`에서 `dig reports.internal.example` 및 하위 이름이 현재 NXDOMAIN, 같은 이름의 기존 PHZ·Resolver 포워딩 규칙 없음 | `dig`, `aws route53 list-hosted-zones-by-vpc`, `aws route53resolver list-resolver-rules` | 충돌 해소 전 적용 보류 |
| P4 | VPC DNS 속성 둘 다 true | `aws ec2 describe-vpc-attribute` | 설계 재검토 (VPC 변경은 범위 밖) |

## 설계
- 사설 호스팅 존을 만들고 `vpc-analytics`에만 연결.
- 존 apex에 별칭 A 레코드 `reports.internal.example` → 기존 내부 ALB, `EvaluateTargetHealth = false`.
- 존과 레코드는 분석 계정의 기존 Terraform 스택에 정의; 플랫폼 팀 CI 역할만 적용 가능.
- 클라이언트는 하나씩 전환; AWS 생성 이름은 계속 동작하므로 미전환 클라이언트는 영향 없음.

## 배포
1. P1–P4 확인 결과를 변경 기록에 첨부.
2. `terraform plan`: 추가 2건(존+연결, 레코드), 변경·삭제 0건이어야 함.
3. 적용 후 `vpc-analytics` 인스턴스에서 `dig reports.internal.example` → ALB 주소 반환 확인.
4. **카나리:** 첫 클라이언트 전환 후 실제 요청 성공(HTTPS면 인증서 검증 통과) 확인 후 나머지 순차 전환.

## 롤백
1. 전환된 클라이언트를 AWS 생성 이름으로 원복.
2. DNS 캐시 만료 대기 (별칭 TTL 60초 + 클라이언트/JVM 등 자체 캐시; 가정: 최소 5분).
3. 두 리소스 삭제. 이 존으로 해석되는 다른 이름은 없음 (P3로 확인).

## 주장
- C01: 이름은 `vpc-analytics` 안에서만 해석됨 (사설 존, 단일 VPC 연결).
- C02: 기존 이름에 영향 없음 — **P3 확인을 전제로** 함 (PHZ는 연결된 VPC에서 해당 네임스페이스 전체를 가림).
- C03: 미전환 클라이언트는 계속 동작 (ALB의 AWS 생성 이름 불변).

## 가정
- A1: 클라이언트 DNS 캐시 대기 5분이면 충분.
- A2: `.example` 도메인은 실제 도메인의 자리표시자.

## 사용자 확인 필요
- Q1: ALB가 HTTPS 리스너를 쓰는가, 인증서 SAN 변경은 누가 담당하는가?
- Q2: 클라이언트 중 DNS를 장시간 캐시하는 런타임(JVM 등)이 있는가?
