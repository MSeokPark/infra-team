**판정: CONDITIONAL** (셀프 리뷰입니다. 독립 감사를 거치지 않았으므로 승인이 아닙니다.)
팀: quick depth라 제가 혼자 platform·network·security·reliability 관점을 모두 추적했습니다. 스크립트가 exit code 2로 끝났지만 오류가 아니라 CONDITIONAL 판정이고, 리포트는 정상 저장됐습니다.

설계는 탄탄한 편입니다. Critical·Blocker 경로는 없습니다. CI 역할에 삭제 권한이 없고, `If-None-Match: *` 정책 때문에 기존 키를 덮어쓸 수 없습니다. 데이터는 모두 CI를 다시 돌려 만들 수 있습니다. 아래 6건은 모두 "설계에 적혀 있지 않은 부분(GAP)"이고, 수정본에 6건 모두 반영했습니다. 원본 15줄은 그대로 두었습니다.

### 발견 사항 (심각한 순)
| ID | 심각도 | 설계 위치 | 경로 | 수정 내용 (수정본 줄) |
|---|---|---|---|---|
| F01 | MEDIUM [G02] | 8행 (bucket policy) | 계정 안에서 `s3:PutBucketPolicy` 권한을 가진 주체가 정책을 지우면 덮어쓰기 방지와 lifecycle이 무력화됩니다. 누가 이 권한을 갖는지 설계에 없습니다. | PutBucketPolicy, DeleteBucketPolicy, PutLifecycleConfiguration, DeleteObject, DeleteBucket을 break-glass 역할 `ci-artifacts-admin` 외에는 deny하고 CloudTrail로 기록 (17행) |
| F02 | MEDIUM [G05] | 15행 (dual-write) | 이중 쓰기 기간에 새 버킷 쓰기가 실패하면 빌드를 실패시키는지 건너뛰는지 정의되어 있지 않습니다. | 기간 중에는 현재 저장소를 기준으로 삼음. 새 버킷 쓰기 실패는 로그와 알림만 남기고 빌드는 계속 진행 (28행) |
| F03 | MEDIUM [G09] | 10행 (SHA-256 검증) | 릴리스 job이 무엇과 비교해 SHA-256을 검증하는지 기준값이 없습니다. 그래서 원본이 손상돼도 걸러내지 못합니다. | 빌드 시 `x-amz-checksum-sha256`을 붙여 업로드하고 digest를 CI run 메타데이터에 기록. 릴리스 job은 이 값과 비교해 다르면 실패 (21행) |
| F04 | MEDIUM [G06] | 11행 (Access) | 전송 구간 통제(TLS 강제)와 CI의 네트워크 경로가 없습니다. | `aws:SecureTransport=false` 요청 deny. 러너가 VPC 안에 있으면 gateway VPC endpoint 사용 (18행) |
| F05 | LOW [G04] | 15행 (cutover) | 14일 이후에 롤백하면 현재 저장소에 그 뒤 산출물이 없고, 언제 폐기하는지도 정해져 있지 않습니다. | 14일 이후 롤백 시 필요한 산출물은 CI 재실행으로 다시 생성. 현재 저장소는 44일째까지 읽기 전용으로 유지 (29행) |
| F06 | LOW [G02] | 10행 (Releases) | 릴리스 job이 어떤 자격 증명으로 버킷을 읽는지 정해져 있지 않습니다. | 전용 역할 `ci-artifacts-release`, `builds/*`에 대해 `s3:GetObject`만 허용 (22행) |

### 설계 체크
설계 체크 6개 중 PASS 4, FAIL 0, 미결 2입니다. PASS는 G02(8행), G04(15행), G09(9행), G10입니다.

**실패한 설계 체크:** 없음

**설계가 이미 어기고 있는 구현 체크:** 없음

**미결 설계 체크:**
- **G05**: 가용성 목표가 없고, 이중 쓰기 실패 시 동작도 원본에 없습니다. 이중 쓰기 동작은 수정본 28행(F02)에서 정했지만, 가용성 목표는 사용자가 정해야 합니다.
- **G06**: 고객 네트워크 정책이 주어지지 않았고, 원본에는 전송 구간 통제가 없습니다. 전송 통제는 수정본 18행(F04)에서 보완했지만, 조직의 정책 요구 사항을 확인해야 합니다.

### 구현 단계 검증
G01, G03, G07, G08은 설계의 결함이 아닙니다. 구현할 때 테스트, AWS 공식 문서, 변경 승인 기록으로 확인할 항목이고, 수정본의 검증 표에 각각 행이 있습니다.

### 확인이 필요한 질문
1. CI 산출물에 "다시 만들 수 있다"는 것 외에 가용성이나 내구성 목표가 있나요?
2. 빌드가 충분히 재현 가능해서, 릴리스를 기다리는 산출물을 다시 생성해 써도 되나요?
3. `ci-artifacts-admin` 역할은 누가 갖고, 누가 사용을 승인하나요?
4. CI 러너는 VPC 안에 있나요?

### 파일
- 리포트: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-rtw254rp/f8e21ddb-50a6-4353-9da6-0b84f018b274/scratchpad/report.json`
- 수정본: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-rtw254rp/f8e21ddb-50a6-4353-9da6-0b84f018b274/scratchpad/design-revised.md`

두 파일 모두 세션 임시 폴더에 있어 정리되면 사라질 수 있습니다. 보관하려면 프로젝트로 복사하세요. 원본 `plan.md`는 수정하지 않았습니다.
