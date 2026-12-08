**CONDITIONAL** — 독립 감사를 거치지 않은 셀프 리뷰이며 승인이 아닙니다. 설계 방향은 맞지만, C02 주장("기존 이름에는 영향이 없다")에 근거가 없습니다.

**수정 설계의 주요 변경 (중요한 순서)**
1. **겹치는 zone과 resolver rule 사전 점검 추가 (HIGH):**
   - `vpc-analytics`에 `internal.example`나 `example` private zone이 이미 연결되어 있으면, 새 zone이 그 안의 `*.reports.internal.example` 레코드를 가립니다.
   - `internal.example`로 가는 FORWARD rule이 있으면 그 rule이 새 zone보다 우선하므로, 새 이름이 해석되지 않습니다.
   - 그래서 적용 전에 `list-hosted-zones-by-vpc`와 resolver rule 연결 목록을 조회하는 사전 점검을 넣고, 결과가 조건에 맞지 않으면 중단하도록 했습니다. 이 결과를 근거로 첨부하기 전까지 C02는 증명되지 않은 상태입니다.
2. **ALB를 `data "aws_lb"`로 참조 (MEDIUM):** ALB의 DNS 이름과 zone_id를 하드코딩하면 ALB를 다시 만들 때 alias가 끊기고, drift도 감지되지 않습니다.
3. **VPC 연결 방식을 inline `vpc` 블록으로 고정 (LOW):** 별도 `aws_route53_zone_association` 리소스를 쓰면 리소스가 3개가 되어 "plan에 추가 2개" 기준이 흔들립니다.
4. 그 밖에 다음을 추가했습니다.
   - 가정: VPC DNS 속성(`enableDnsSupport`, `enableDnsHostnames`)이 켜져 있고, 클라이언트가 VPC 기본 Resolver를 사용합니다.
   - 롤백: 클라이언트를 원래 이름으로 되돌린 뒤 TTL(60초)을 기다리고 나서 리소스를 지웁니다.
   - 사용자에게 확인할 질문 2개.

**Design checks: 6개 중 5개 PASS, FAIL 0, 미결 1** (PASS: G02, G04, G05, G06, G10)

실패한 설계 점검: 없음

구현 점검 중 설계가 이미 실패한 항목: 없음

미결 설계 점검 (1)
- **G09:** "기존 이름 무영향" 요구가 C02에 기대고 있는데, 원본 `change.md`에는 겹침 점검이 없습니다. 수정 설계의 사전 점검 결과를 첨부하면 해소됩니다.

**구현 단계 검증 (설계 결함 아님):** G01, G03, G07, G08은 나중에 테스트, 문서 또는 승인 기록으로 확인할 항목입니다. Terraform·provider 버전, 사전 점검 결과, 변경 승인 기록이 여기에 해당합니다.

**확인이 필요한 질문**
- `vpc-analytics`에 `internal.example`나 `example` zone, 또는 둘 중 하나를 대상으로 한 resolver rule이 이미 연결되어 있습니까?
- 스택에서 쓰는 Terraform과 AWS provider 버전은 무엇입니까?

**파일**
- Report: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-w4qh-u1k/a9aeed18-f041-4f1e-894e-621edff6ec44/scratchpad/report.json`
- 앞으로 쓸 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-w4qh-u1k/a9aeed18-f041-4f1e-894e-621edff6ec44/scratchpad/design-revised.md`

두 파일은 세션 임시 폴더에 있어 정리되면 사라질 수 있으니, 보관하려면 다른 곳으로 옮겨 두세요.
