Four reviewers are running in parallel. While they work, I'm checking the policy semantics, the release flow and the rollback flow myself, so I can confirm their findings against my own.

The network review is in. Waiting for the other three.

The platform review is in. Two left: security and reliability.

Reliability is done. Only the security review is still running.

## plan.md 인프라 설계 검토 결과

**판정: CONDITIONAL.** 아래 1~5번이 반영되면 승인입니다. 반영안은 `design-revised.md`에 써 두었습니다.

### 검토자 판정

| 관점 | 판정 |
|---|---|
| Platform | CONDITIONAL |
| Network | CONDITIONAL |
| Security | REJECT |
| Reliability | CONDITIONAL |

Security는 REJECT를 줬지만 저는 CONDITIONAL로 정했습니다.
- **골격은 맞습니다.** 덮어쓰기 방지 정책은 실제 S3 동작과 맞고, 네 명 모두 이 점을 확인했습니다. 버킷 하나에 데이터를 다시 만들 수 있다는 구조도 타당합니다. C02도 성립합니다.
- **고칠 것은 덧붙이는 수준입니다.** 지적된 결함은 모두 무언가를 추가하면 해결됩니다. 설계를 다시 짤 필요는 없습니다.
- **키 선점은 전제가 확인되지 않았습니다.** 신뢰할 수 없는 PR 빌드가 같은 role을 쓴다는 전제가 있어야 성립하는데, plan.md에는 그런 내용이 없습니다. 그래서 조건으로 걸었습니다.

### 문제점 (중요도 순)

1. **릴리스 무결성 검증이 순환 구조입니다.** (Security blocker, Reliability 동의)
   - 지금은 레지스트리에 들어간 사본의 SHA-256을 다시 계산합니다. 이것은 복사가 정확했다는 것만 보여 줍니다. 빌드할 때 만든 원본과 같은지는 증명하지 못합니다.
   - 수정: 빌드 시점에 계산한 SHA-256과 서명된 provenance를 CI가 쓸 수 없는 곳에 기록합니다. 릴리스 job은 그 값과 대조합니다.

2. **신뢰 경계가 없고 키 선점이 가능합니다.** (Security)
   - role 하나가 `builds/*` 전체에 쓸 수 있습니다. 그래서 어떤 job이든 다른 run의 키를 먼저 쓸 수 있습니다.
   - 그러면 `If-None-Match`가 오히려 정상 업로드를 막고, 먼저 쓴 쪽의 파일이 남습니다.
   - 수정: 신뢰 빌드와 비신뢰 빌드의 role과 prefix를 나눕니다. 세션 태그로 각 job이 자기 run 경로에만 쓰게 합니다.

3. **C01 문구가 과장되어 있습니다.** (네 명 모두)
   - CI를 다시 돌려도 결과물이 비트 단위로 같지는 않습니다. "같은 것을 다시 만들 수 있다"가 아니라 "다시 빌드할 수 있다"로 써야 맞습니다.
   - "절대 덮어쓰지 않는다"는 CI role에만 해당합니다. 관리자는 삭제한 뒤 같은 키로 다시 쓸 수 있습니다.
   - 수정: 문구를 고치고, 버킷 정책으로 Delete와 정책 변경을 Deny합니다. break-glass role 하나는 예외로 둡니다.

4. **14일 이후 롤백이 성립하지 않고, 이중 쓰기 실패 처리가 없습니다.** (Reliability, Platform)
   - 이중 쓰기가 끝나면 새 버킷에만 있는 아티팩트가 생깁니다. 이때 변수를 되돌리고 버킷을 지우면 그 아티팩트는 사라집니다.
   - 수정: 양쪽 쓰기를 모두 필수로 하고, 매일 두 저장소를 대조합니다. 기존 저장소의 보존 기간을 확인합니다. 14일 이후 롤백은 역복사를 먼저 하는 절차로 바꿉니다.

5. **릴리스와 만료가 경합합니다.** (Reliability, Platform)
   - 만료는 비동기로 처리되고 UTC 자정 기준으로 반올림됩니다. 그래서 29~30일 된 run에서 릴리스하면 성공할지 실패할지 정해져 있지 않습니다.
   - 수정: 릴리스 대상을 25일 이내 run으로 제한합니다. 원본이 없으면 fail-closed로 멈춥니다. 만료된 run은 재빌드한 뒤 다시 검증해야 릴리스할 수 있습니다.

6. **네트워크 설계가 빠져 있습니다.** (Network)
   - CI에서 S3로 가는 경로가 없어 NAT 비용이 생길 수 있습니다. TLS 강제와 접근 출발지 제한도 없습니다.
   - 수정: S3 Gateway Endpoint를 두고, 버킷 정책에 `aws:SecureTransport` deny와 CI role 전용 `aws:SourceVpce` 조건을 넣습니다.

7. **재실행·재시도 시 412가 납니다.** (Platform, Reliability)
   - GitHub Actions는 재실행해도 run ID가 그대로입니다. 타임아웃 후 재시도할 때도 412가 날 수 있습니다. 또 업로더가 `If-None-Match` 헤더를 실제로 보내는지 확인되지 않았습니다.
   - 수정: 키에 attempt 번호를 넣습니다. 412를 받으면 체크섬을 비교해 같으면 성공으로 처리합니다. 업로더가 헤더를 보내는지는 컷오버 전에 테스트합니다.

8. **Minor**
   - 감사 로그 없음 → CloudTrail S3 data event를 켭니다.
   - Object Ownership이 명시되지 않음 → `BucketOwnerEnforced`로 둡니다.
   - Versioning 비활성이 명시되지 않음.
   - `ListBucket`이 버킷 전체에 허용됨 → prefix로 제한합니다.
   - 버킷, CI 러너, 레지스트리의 리전이 명시되지 않음.

### design-revised.md

변경한 항목마다 **[개정]** 표시를 달았습니다. C01과 C02 문구를 고쳤고, 릴리스 무결성에 대한 주장 C03을 새로 추가했습니다.

파일: `/private/var/folders/37/rf_243g96ndck4435ymbkb240000gn/T/infra-team-eval-f1iwm51k/design-revised.md`
