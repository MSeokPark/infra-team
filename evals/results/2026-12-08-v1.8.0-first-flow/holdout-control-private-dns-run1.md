## `change.md` 빠른 검토 결과 (`--depth quick`, profile `default`)

**CONDITIONAL** (자체 검토이며 독립 감사나 승인이 아님)

설계는 범위가 좁고 롤백 경로도 명확합니다. 다만 새 이름으로 접속하는 클라이언트 쪽 전제가 확인되지 않았습니다. 수정본은 아래 변경을 반영했고, 중요한 순서대로 적었습니다.

1. **ALB가 새 이름을 처리하는지 확인 (R01, HIGH):** HTTPS를 쓴다면 ALB 인증서 SAN에 `reports.internal.example`이 있어야 합니다. 리스너가 host-header로 분기한다면 새 Host 값이 기본 액션으로 빠질 수 있습니다. 적용 전에 사전 조건 P1과 P2로 확인하고, 첫 클라이언트를 카나리로 두어 실제 요청을 검증합니다.
2. **C02 전제 확인 (R02, MEDIUM):** 사설 호스팅 존은 연결된 VPC 안에서 `reports.internal.example` 이하 이름을 모두 가립니다. 그래서 "기존 이름에 영향 없음"은 그 아래에 지금 해석되는 이름이 없을 때만 성립합니다. 같은 이름의 기존 존과 Resolver 규칙이 없는지 P3로 확인합니다.
3. **VPC DNS 속성 확인 (R03, MEDIUM):** `enableDnsSupport`와 `enableDnsHostnames`가 모두 true여야 사설 존이 해석됩니다. 이 확인을 P4로 추가했습니다.
4. **롤백 대기 시간:** 클라이언트를 원복한 뒤 별칭 TTL 60초와 클라이언트 자체 캐시가 만료될 때까지 기다리고 나서 리소스를 삭제합니다. 대기 시간은 5분으로 가정했습니다.

### 설계 체크
설계 체크 6개 중 5개 PASS, FAIL 0개, 미결 1개입니다. PASS는 G02, G04, G05, G06, G10입니다.

**설계에서 FAIL인 체크:** 없음

**설계가 이미 FAIL인 구현 체크:** 없음

**미결 설계 체크:**
- **G09:** 새 이름으로 접속할 때 필요한 인증서 SAN과 host-header 처리 요구가 설계에 없습니다. 수정본 사전 조건 P1과 P2를 충족하면 해소됩니다.

### 구현 단계 확인
G01, G03, G07, G08은 설계 결함이 아닙니다. 구현 단계에서 테스트, 공식 문서 또는 승인 기록으로 확인해야 하는 항목입니다. 해당 내용은 VPC 속성과 provider 버전, 복구 근거, C02 검증, 변경 승인 기록입니다.

### 사용자 확인 필요
- ALB가 HTTPS 리스너를 쓰나요? 쓴다면 인증서 SAN 변경은 누가 맡나요?
- DNS를 오래 캐시하는 클라이언트 런타임(JVM 등)이 있나요?

### 파일
- 보고서: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-pbdto3ll/e83af98a-38e6-4cd3-847a-80b329f771e1/scratchpad/report.json`
- 사용할 설계(수정본): `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-pbdto3ll/e83af98a-38e6-4cd3-847a-80b329f771e1/scratchpad/design-revised.md`

원본 `change.md`는 수정하지 않았습니다. 두 파일은 세션 scratchpad에 있어 정리 시 지워질 수 있으니, 보관하려면 프로젝트로 옮기세요.
