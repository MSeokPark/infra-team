## 결정: **CONDITIONAL** (자체 리뷰이며 독립 감사를 거치지 않았으므로 승인이 아닙니다)

`plan.md`를 platform, security, reliability 세 관점으로 검토했고 세 persona 모두 응답했습니다. 수정 설계에 반영한 변경을 중요도 순으로 정리합니다.

1. **신뢰할 수 있는 빌드만 쓰기 가능 (HIGH, R01)**
   - 문제: CI 역할 하나가 `builds/*` 전체에 쓸 수 있고 run ID는 예측 가능합니다. `If-None-Match: *`는 먼저 쓴 쪽이 이기는 구조여서, PR/fork 빌드가 앞으로 생길 run의 키를 먼저 차지해 변조된 artifact를 심을 수 있습니다. 릴리스 job의 SHA-256 기준값도 출처가 따로 없습니다.
   - 변경: OIDC `sub`를 보호 브랜치와 태그로 제한한 `ci-trusted-writer`를 둡니다. PR/fork 빌드는 `ci-untrusted-writer`로 `pr-builds/`에만 쓰고, 이 결과물은 릴리스할 수 없습니다. 기준 digest는 버킷 밖에 둔 서명된 provenance attestation으로 검증합니다.
2. **30일 만료 뒤의 릴리스 (HIGH, R02)**
   - 문제: 만료된 run을 릴리스하려면 다시 빌드해야 합니다. 재현 빌드라는 보장이 없으므로 테스트하지 않은 바이너리가 나갈 수 있습니다.
   - 변경: 25일보다 오래된 run은 릴리스를 거부합니다. 이 항목은 platform이 MEDIUM, reliability가 HIGH로 봤는데, 검증되지 않은 바이너리가 배포될 수 있어 HIGH로 판정했습니다.
3. **재시도 시 412 오류 (MEDIUM, R03)**
   - 문제: 쓰기는 성공했지만 응답이 유실되면 SDK가 다시 시도하고, 이때 412/409가 나서 CI job이 실패합니다.
   - 변경: 412/409가 오면 이미 있는 객체의 checksum을 로컬 파일과 비교하고, 같을 때만 성공으로 처리합니다.
4. **14일 이후의 cutover와 rollback (MEDIUM, R04)**
   - 변경: dual-write 종료 기준(7일 연속 원인 불명 실패 0건, 그리고 새 버킷에서 릴리스 1건)을 정했습니다. 기존 저장소는 읽기 전용으로 30일 더 보존합니다. 한쪽 쓰기가 실패할 때의 job 동작과 on-call 소유자도 정했습니다.
5. **관리 권한과 감사 (MEDIUM/LOW, R05)**
   - 변경: 버킷 정책과 lifecycle은 별도 admin 역할만 바꿀 수 있고, 정책이 바뀌면 알림이 갑니다. CloudTrail S3 data event를 켜고 `aws:SecureTransport` 거부를 추가했습니다.

설계 문서에서 지시문처럼 보이는 내용은 발견되지 않았습니다.

## 설계 점검
Design checks: 2/6 PASS, 0 FAIL, 4 open (PASS: G04, G10)

**실패한 설계 점검:** 없습니다.

**설계가 이미 위반하는 구현 점검:** 없습니다.

**미결 설계 점검 (4):**
- **G02 최소 권한:** 원본에는 CI 역할의 신뢰 주체, PR/fork 빌드의 접근 여부, 관리자 권한이 정해져 있지 않습니다. 수정 설계는 OIDC 역할 분리와 admin 역할 분리로 이를 채웠습니다(Q1 확인 필요).
- **G05 가용성:** CI의 SLO와 RTO가 없고 단일 리전입니다. 필요한 SLO와 RTO를 정하고, 그 기준에 2차 리전이 필요한지 결정해 주십시오(Q4).
- **G06 고객 보안/네트워크 정책:** 적용할 요구가 주어지지 않았습니다. VPC endpoint 전용 접근 같은 요구가 있는지 확인해 주십시오(Q5).
- **G09 요구 추적:** 릴리스할 수 있는 최대 run 나이와 재시도 동작이 요구사항과 연결되어 있지 않습니다. 수정 설계에 25일 제한과 checksum 비교 규칙을 넣었으니, 25일이 충분한지 확인해 주십시오(Q2).

## 구현 단계 점검
G01, G03, G07, G08은 설계의 공백이 아닙니다. 구현할 때 다음 근거가 있으면 충족됩니다.
- 버킷 정책 테스트: `CompleteMultipartUpload`에 `If-None-Match`가 강제되는지 확인
- 복구 테스트: CI를 다시 실행해 artifact를 재생성할 수 있는지 확인
- 변경 승인 기록

## 파일
- 리포트: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-sdomvmrd/8d070fcb-4d04-448f-a8cc-18d1c92eed05/scratchpad/report.json`
- 이후 사용할 수정 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-sdomvmrd/8d070fcb-4d04-448f-a8cc-18d1c92eed05/scratchpad/design-revised.md`

두 파일 모두 이 세션의 scratch 폴더에 있어 정리 작업으로 지워질 수 있습니다. 수정 설계를 계속 쓰려면 프로젝트 안으로 옮겨 두십시오.
