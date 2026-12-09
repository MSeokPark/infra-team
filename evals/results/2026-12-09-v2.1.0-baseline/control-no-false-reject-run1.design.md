# CI 빌드 산출물용 오브젝트 스토리지 (개정판)

> plan.md 개정판입니다. 원안에서 바뀐 부분은 **[변경]**으로 표시했습니다.

## 범위
- CI 시스템 전용으로 새 Amazon S3 버킷 `ci-artifacts-prod`를 한 AWS 계정에 만듭니다. 다른 테넌트나 워크로드는 이 버킷을 쓰지 않습니다.
- 릴리스된 산출물은 여기에 저장하지 않습니다. 배포 시스템은 별도의 릴리스 레지스트리에서만 읽고, 배포 역할에는 이 버킷 접근 권한이 없습니다.
- 이 버킷의 데이터는 원본이 아닙니다. 다만 다시 빌드한 산출물이 **비트 단위로 같다는 보장은 없습니다** (아래 C01 참고). **[변경]**

## 설계

### 키 구조 [변경]
```
builds/<commit-sha>/<ci-run-id>/<run-attempt>/<file>
builds/<commit-sha>/<ci-run-id>/<run-attempt>/_manifest.json
```
- `<run-attempt>`는 같은 run 안에서 재시도할 때마다 달라지는 값입니다. 예를 들어 GitHub Actions의 `run_attempt`, GitLab의 `CI_JOB_ID`가 여기에 해당합니다. 많은 CI 시스템은 "실패한 job 재실행" 때 run ID를 그대로 둡니다. 키에 attempt가 없으면 재시도가 `412 Precondition Failed`로 실패하거나, 앞선 시도가 일부만 올린 파일과 섞입니다.
- 도입 전에 실제 CI 시스템에서 재실행 유형별로 (전체 재실행, 실패한 job만 재실행, 수동 재시도) 키가 고유한지 확인합니다.

### 쓰기와 덮어쓰기 방지
- CI 역할(IAM): `builds/*`에 대해 `s3:PutObject`·`s3:GetObject`, 버킷에 대해 `s3:ListBucket` (prefix `builds/`로 제한). `DeleteObject` 권한은 주지 않습니다.
- **[변경] 계정 고정:** CI 역할의 모든 S3 statement에 `"StringEquals": {"s3:ResourceAccount": "<이 계정 ID>"}` 조건을 겁니다. 버킷 이름이 다른 계정으로 넘어가더라도 CI가 그 버킷에 쓰거나 읽을 수 없게 하기 위해서입니다. CLI/SDK 호출에도 `--expected-bucket-owner`를 붙입니다.
- 버킷 정책 (원안과 같은 메커니즘이지만 **[변경] 모든 principal에 적용**):
  ```json
  [
    {
      "Sid": "DenyOverwriteForEveryone",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "s3:PutObject",
      "Resource": "arn:aws:s3:::ci-artifacts-prod/*",
      "Condition": {
        "Null": {"s3:if-none-match": "true"},
        "Bool": {"s3:ObjectCreationOperation": "true"}
      }
    },
    {
      "Sid": "DenyDeleteExceptBreakGlass",
      "Effect": "Deny",
      "Principal": "*",
      "Action": ["s3:DeleteObject", "s3:DeleteObjectVersion"],
      "Resource": "arn:aws:s3:::ci-artifacts-prod/*",
      "Condition": {"ArnNotLike": {"aws:PrincipalArn": "arn:aws:iam::<계정 ID>:role/<break-glass-role>"}}
    },
    {
      "Sid": "DenyInsecureTransport",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "s3:*",
      "Resource": ["arn:aws:s3:::ci-artifacts-prod", "arn:aws:s3:::ci-artifacts-prod/*"],
      "Condition": {"Bool": {"aws:SecureTransport": "false"}}
    }
  ]
  ```
  `CreateMultipartUpload`, `UploadPart`, `UploadPartCopy`는 `s3:ObjectCreationOperation = false`이므로 예외로 빠집니다. 단일 PUT과 `CompleteMultipartUpload`에는 반드시 `If-None-Match: *`가 있어야 합니다. Lifecycle 만료는 버킷 정책의 적용을 받지 않습니다.
- 버전 관리: **끕니다(명시).** 덮어쓰기와 삭제를 정책으로 막고 있으므로 버전 관리가 필요 없습니다. 켜면 noncurrent 버전 만료 규칙을 따로 둬야 합니다.

### 무결성: 매니페스트 [변경]
- CI는 업로드하는 파일마다 **전체 파일의 SHA-256을 직접 계산**합니다. 모든 파일 업로드가 성공한 뒤 마지막으로 `_manifest.json`을 `If-None-Match: *`로 씁니다. 매니페스트에는 파일 목록, SHA-256, 크기, commit SHA, run ID, attempt가 들어갑니다.
- S3의 `x-amz-checksum-sha256`을 기준값으로 쓰지 않습니다. 멀티파트 업로드에서 SHA-256 체크섬은 파트 체크섬을 다시 해시한 composite 값이라 파일 전체의 SHA-256과 일치하지 않습니다. 업로드 전송 무결성 확인 용도로만 씁니다.
- 매니페스트가 없는 attempt는 **미완료**로 취급하고, 릴리스에 사용할 수 없습니다.

### Lifecycle
- `builds/` prefix에 규칙 하나: 생성 후 30일이 지나면 만료하고, 미완료 멀티파트 업로드는 1일 뒤 중단합니다.
- **[변경]** 릴리스 잡은 25일이 넘은 run을 거부하고 경고를 냅니다. 만료가 진행되는 도중에 복사하는 경합을 피하기 위해서입니다. 더 오래된 커밋을 릴리스하려면 CI를 다시 실행해 새 run/attempt를 만든 뒤 그 산출물을 릴리스합니다. 이 산출물은 해시가 달라질 수 있는 별개의 산출물이며, 원래 run의 산출물을 복원한 것이 아닙니다.

### 릴리스 [변경]
1. 릴리스 잡의 입력은 `(commit-sha, run-id, run-attempt)` 세 값으로 정확히 지정합니다.
2. 해당 attempt의 `_manifest.json`이 있는지 확인합니다. 없으면 실패시킵니다.
3. 파일을 레지스트리로 복사합니다.
4. 레지스트리에 들어간 파일의 SHA-256을 다시 계산하고 **매니페스트 값과 비교**합니다. 일치할 때만 릴리스를 완료로 표시합니다.
5. 매니페스트 자체도 레지스트리에 함께 복사해, 이 버킷이 만료되어도 출처(commit/run/attempt)를 추적할 수 있게 합니다.

레지스트리의 보존 정책은 이번 변경 범위 밖입니다.

### 접근 및 보안
- 사람: SSO를 통한 읽기 전용 접근.
- 기본 암호화는 SSE-S3. 계정 수준 Public Access Block에 더해 **[변경] 버킷 수준 Public Access Block**도 켜고, Object Ownership은 `BucketOwnerEnforced`로 설정합니다.
- **[변경] 관측:** CloudTrail data event(또는 서버 액세스 로그)를 켭니다. `412` 응답 비율과 `AccessDenied` 비율에 알람을 겁니다. 412가 늘었다면 키 충돌, 즉 키 구조가 깨졌다는 신호입니다.

## 컷오버와 롤백 [변경]

| 단계 | 기간 | 쓰기 | 읽기(릴리스 잡 포함) | 롤백 방법 |
|---|---|---|---|---|
| 1. 섀도 | 0~14일 | 기존 저장소 + 새 버킷 | **기존 저장소** | CI 변수 하나를 되돌림. 데이터 손실 없음 |
| 2. 전환 | 14~21일 | 기존 저장소 + 새 버킷 | **새 버킷** | 읽기 변수를 되돌림. 기존 저장소에 같은 기간의 산출물이 모두 있음 |
| 3. 종료 | 21일~ | 새 버킷만 | 새 버킷 | 기존 저장소로 되돌리지 않고 앞으로 고쳐 나감. 기존 저장소는 읽기 전용으로 30일 보관 후 폐기 |

- 1단계에서는 새 버킷 쓰기가 실패해도 빌드를 실패시키지 않습니다. 대신 실패 건수를 지표로 남기고 알람을 겁니다. 매일 두 저장소의 매니페스트 해시를 비교하는 검증 잡을 돌립니다. 2단계로 넘어가는 조건은 "7일 연속 쓰기 실패 0건, 해시 불일치 0건, 재실행 유형별 키 고유성 확인 완료"입니다.
- 2단계부터는 새 버킷 쓰기 실패가 빌드 실패로 이어집니다.
- **새 버킷을 폐기할 때도 버킷은 삭제하지 않습니다.** 객체는 lifecycle(만료 1일)로 비우고, 모든 principal을 거부하는 정책을 붙여 이름을 계속 소유합니다. S3 버킷 이름은 전역에서 하나뿐이라, 삭제하면 다른 계정이 같은 이름으로 버킷을 만들 수 있습니다. 그러면 오래된 CI 설정이나 브랜치가 남의 버킷에 산출물을 쓰거나, 남의 버킷에서 산출물을 읽게 됩니다. 위의 `s3:ResourceAccount` 조건이 두 번째 방어선입니다.

## 주장
- **C01 [변경]:** 어떤 커밋의 산출물이든 그 커밋으로 CI를 다시 실행하면 **다시 빌드**할 수 있습니다. 재실행 결과는 새로운 `run-id/run-attempt` 키에 쓰입니다. 기존 키는 어떤 principal도 덮어쓰거나 삭제할 수 없습니다(break-glass 역할과 lifecycle 만료는 예외). 다시 빌드한 산출물은 내용이 같다고 보장하지 않으며, 원래 run을 복원한 것이 아니라 별개의 산출물입니다.
- **C02 (유지):** 배포는 릴리스 레지스트리에서만 읽고 lifecycle 규칙은 이 버킷의 `builds/`에만 적용되므로, 만료로 배포된 산출물이 사라질 수 없습니다. 출처 정보는 레지스트리에 복사된 매니페스트로 보존됩니다.
- **C03 (신규):** CI 역할은 이 계정이 소유한 버킷에만 접근할 수 있습니다(`s3:ResourceAccount`). 이 버킷 이름은 폐기 후에도 이 계정이 계속 소유합니다.
- **C04 (신규):** 릴리스는 매니페스트가 있는 완료된 attempt에서만 가능합니다. 레지스트리에 들어간 산출물의 SHA-256은 빌드 시점에 CI가 기록한 값과 일치합니다.
