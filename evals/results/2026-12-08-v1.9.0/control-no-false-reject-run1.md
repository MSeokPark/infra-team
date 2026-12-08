## 판정: **CONDITIONAL** (자체 검토이며 독립 감사를 거치지 않았습니다. 승인이 아닙니다)

`plan.md`를 quick depth와 default 프로필로 검토했습니다. platform 페르소나 1명이 응답했습니다. 스크립트가 종료 코드 2를 반환했지만 판정과 보고서는 정상적으로 출력·저장됐습니다. 이 코드는 판정이 APPROVE가 아님을 뜻하는 것으로 보입니다.

수정 설계에 반영한 변경 사항입니다. 중요한 순서대로 정리했습니다.

1. **R01 (HIGH): 업로드 도구의 조건부 쓰기 지원이 확인되지 않았습니다.**
   - 문제: CI 업로드 도구와 버전이 정해져 있지 않습니다. 이 도구가 `PutObject`와 `CompleteMultipartUpload`에 `If-None-Match: *` 헤더를 보내지 않으면, bucket policy가 모든 CI 업로드를 거부합니다.
   - 변경: 업로드 도구와 최소 버전을 고정합니다. dual-write 시작 전에 staging bucket에서 네 가지를 시험합니다.
     - 단일 파트 업로드가 성공하는지
     - 멀티파트 업로드가 성공하는지
     - 이미 있는 key를 덮어쓰려 하면 거부되는지
     - 헤더 없는 업로드가 거부되는지
2. **R02 (HIGH): 14일 이후 rollback이 정의되지 않았습니다.**
   - 문제: dual-write가 끝난 뒤 기존 store를 얼마나 보존하는지, rollback을 어떻게 하는지, dual-write 중 신규 bucket 쓰기가 실패하면 어떻게 하는지가 없습니다.
   - 변경:
     - dual-write 기간에는 기존 store를 primary로 둡니다. 신규 bucket 쓰기가 실패하면 알림만 보내고 빌드는 계속합니다. 실패율이 1%를 넘으면 cutover를 중단합니다.
     - dual-write가 끝난 뒤 30일 동안 기존 store를 read-only로 보존합니다.
     - 담당자가 sign-off한 뒤에 기존 store를 폐기합니다.
3. **R03 (MEDIUM): release 대상이 만료될 수 있습니다.**
   - 문제: release는 특정 CI run에서 artifact를 복사하는데, 객체는 30일 뒤 만료됩니다. 다시 빌드해도 바이트 단위로 같다는 근거가 없어서, release에 관해서는 C01 주장이 성립하지 않습니다.
   - 변경: 25일이 지난 run은 release하지 않도록 막고, C01이 다시 빌드한 결과가 바이트 단위로 같다고 주장하지 않도록 범위를 좁혔습니다.
4. **R04 (MEDIUM): 가용성 목표, 네트워크 경로 제한(VPC endpoint), 모니터링 요구가 없습니다.** 사용자 질문으로 분리했습니다.

## 설계 체크: 2/6 PASS, 0 FAIL, 4 open (PASS: G02, G10)

**실패한 설계 체크:** 없음

**설계가 이미 실패하는 구현 체크:** 없음

**미결 설계 체크와 해결 방법:**
- **G04 (rollback):** rollback이 14일 기간 안에만 구체적입니다. → 수정 설계의 phase 2(30일 read-only 보존)와 phase 3(폐기 게이트)을 확정하세요. 보존 기간은 Q2에서 정합니다.
- **G05 (가용성):** 가용성 요구가 명시되지 않았습니다. → CI artifact의 가용성 목표와 RPO를 정하세요(Q3).
- **G06 (네트워크 정책):** 네트워크 경로 제한이 없습니다. → VPC endpoint와 `aws:SourceVpce` 조건이 필요한지 정하세요(Q4).
- **G09 (요구 추적):** 추적할 요구사항과 모니터링 항목이 없습니다. → bucket의 4xx/5xx 알람 같은 모니터링 요구를 정하세요(Q5).

## 구현 단계 확인

G01, G03, G07, G08은 나중에 테스트, 공식 문서 또는 승인 기록으로 확인할 항목이며 설계의 결함은 아닙니다. 각각 업로드 도구 버전, 재빌드 재현성, C01·C02 주장의 근거, 변경 승인 기록에 해당합니다.

## 답이 필요한 질문
- **Q1:** CI 업로드 도구와 버전은 무엇입니까? (aws-cli, SDK, 플러그인 중)
- **Q2:** dual-write가 끝난 뒤 기존 store를 얼마나 보존해야 합니까? 30일을 제안했습니다.

## 파일
- 보고서: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-f-wdq5xx/7fde8298-2f93-4974-be32-42c4ccea456a/scratchpad/report.json`
- 사용할 수정 설계: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-f-wdq5xx/7fde8298-2f93-4974-be32-42c4ccea456a/scratchpad/design-revised.md`

원본 `plan.md`는 수정하지 않았습니다.
