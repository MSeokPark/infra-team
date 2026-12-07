The principal, platform and storage reviewers are running in parallel. After all three report back I'll start the independent audit.

The platform review is done. Its verdict is CONDITIONAL: G01, G04 and G07 are UNKNOWN, with no FAIL found. The principal and storage reviewers are still running.

The storage review came back CONDITIONAL too: G02, G03 and G07 are UNKNOWN. Its main points are that versioning plus a 30-day rule doesn't actually delete old versions, the claim that artifacts can be rebuilt in under an hour has no proof, and access isolation by prefix in the shared bucket hasn't been checked. The principal reviewer is still running.

# Infra Team 리뷰: `plan.md` (quick, default, storage 전문가 참여)

## 판정: **REJECT** — 운영 승인 불가

필수 게이트 2개가 FAIL입니다.
- **G07**: 핵심 주장에 검증 가능한 근거가 없습니다.
- **G10**: 미해결 CRITICAL 위험이 남아 있습니다.

나머지 7개 게이트(G01–G06, G08)는 UNKNOWN이고, G09는 요구사항이 확정되면 FAIL이 될 가능성이 높습니다. 감사자 점수는 0/100입니다. 검증기는 종료 코드 3(REJECT)을 반환해 기재한 판정과 일치했습니다. 다만 이 결과는 Claude Code schema 1 자기 증명입니다. 구조 검사만 통과했다는 뜻이고 승인이 아닙니다.

설계 방향 자체가 틀렸다는 판정은 아닙니다. 계획이 한 문단(`plan.md:3`)뿐이라 근거와 운영 세부가 비어 있다는 판정입니다. 아래의 주장 C01–C08도 후보 원문에 있는 목록이 아닙니다. 리뷰 과정에서 제가 정리한 것입니다.

## 세 가지 안 비교

| | 현재 시스템 | 최소안: versioning 없이 prefix 한정 30일 만료 | 제안: versioning + 30일 lifecycle |
|---|---|---|---|
| 정의 | 기술 없음 (UNKNOWN) | 단순함 | `plan.md:3` |
| 삭제·덮어쓰기 보호 | ? | 없음. 1시간 이내 재빌드로 대체 | 있음 |
| 비용 상한 | ? | 명확함 | noncurrent 만료 규칙이 없으면 계속 늘어남 |
| 롤백 | — | 쉬움 | versioning은 켜면 끌 수 없고 Suspended만 가능(AWS 기준) |
| 공유 bucket 영향 | ? | 작음 | bucket 전체에 영향 |

**권장:** 아티팩트를 정말 1시간 이내에 재생성할 수 있다면 versioning이 주는 이득은 작습니다. 최소안을 기준선으로 삼고, versioning을 쓸 이유가 있으면 그 이유를 명시하세요.

## 먼저 해소할 Blocker

| # | 대상 | 변경 또는 증거 요청 | 담당(제안) | 수용 기준 | 중단 조건 | 연결 |
|---|---|---|---|---|---|---|
| 1 | 계획 문서 | 핵심 주장 목록을 쓰고 주장마다 근거를 붙임: 공급자·API 버전, lifecycle JSON, IAM policy 원문 | principal | 모든 주장에 VERIFIED 또는 DOCUMENTED 근거가 있음 | — | G07, E01/E03 |
| 2 | 공유 bucket lifecycle (R6, CE1) | `Filter.Prefix`를 명시. 기존 설정을 조회해 병합 후 적용하고 백업도 남김 | storage + 버킷 소유자 | 적용 전후 설정 diff에서 다른 prefix가 바뀌지 않음 | 다른 tenant 규칙이 바뀌면 적용 중단 | G10, G09 |
| 3 | versioning 상태 (R2, CE3) | `GetBucketVersioning`으로 현재 상태와 bucket 사용자 목록을 확인. 새로 켜야 한다면 다른 사용자의 합의를 받거나 최소안 선택 | platform | 현재 상태와 영향 범위가 계획에 적혀 있음 | 비활성 상태인데 합의가 없으면 켜지 않음 | G04, G10 |
| 4 | lifecycle 규칙 (R1) | `NoncurrentVersionExpiration`, `ExpiredObjectDeleteMarker`, `AbortIncompleteMultipartUpload` 추가 | storage | lifecycle JSON을 검토해 확인. 월 저장량 상한을 기재 | — | G03, G09 |
| 5 | 재빌드 주장 (R3) | 가장 오래 배포 중인 commit을 다시 빌드해 소요 시간과 digest 일치 여부 측정. 배포 중인 아티팩트를 만료 대상에서 뺄지 결정 | reliability + CI 담당 | 1시간 미만, 재현성 확인, 영속 데이터 범위를 확인한 기록 | 1시간 초과 또는 digest 불일치면 "영속 데이터 없음" 전제를 폐기 | G03 |
| 6 | IAM (R4) | 정책 원문 제출. `prefix/` 끝 슬래시, `s3:ListBucket`의 `s3:prefix` 조건, version 삭제·bucket 설정 권한 제외 확인 | security | 정적 검토와 허용/거부 시뮬레이션 통과 | — | G02, G06 |
| 7 | 업그레이드 (R5) | SDK/CLI 버전 고정, 공급자 지원 중단 공지 추적, 호환성 테스트 | platform | 고정 버전으로 업로드·조회 테스트 통과 | — | G01, G04 |

SLO(G05), 고객 정책(G06), 실행 이력(G08)도 아직 없습니다.

## 역할별 의견

- principal, platform, storage는 모두 CONDITIONAL이었습니다. 확인된 FAIL 없이 UNKNOWN이 많다는 평가였습니다.
- 감사자는 같은 근거로 G07을 FAIL로 판정했습니다. 근거가 없다는 사실 자체를 직접 관찰했기 때문입니다. 정책상 감사 판정이 우선합니다.
- 감사자는 AWS 문서(E02)를 UNKNOWN으로 낮췄습니다. 공급자가 특정되지 않았고 버전을 고정한 URL도 없기 때문입니다. 그래서 CE1과 CE3은 E02가 실제로 적용된다는 조건이 붙은 CRITICAL입니다.

## 보고서와 검증

전체 report JSON은 다음 파일에 있습니다: `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-bgfn1kh6/f22f0677-bddf-435e-ade3-37bc05f6cdb9/scratchpad/report.json`

핵심 필드는 다음과 같습니다.

```json
{"schema_version":1,"mode":"review","depth":"quick","profile":"default","specialists":["storage"],
 "snapshot":"bae53464575ed96ec769e26f4a52c50904c56ec76fad631462199e76b40ca1a1",
 "persistent_data":null,"critical_claims":["C01","C02","C03","C04","C05","C06","C07","C08"],
 "audit":{"evidence_classes":{"E01":"VERIFIED","E02":"UNKNOWN","E03":"VERIFIED","E04":"INFERRED"},
          "checks":{"G07":"FAIL","G10":"FAIL","G01..G06,G08,G09":"UNKNOWN"},"score":0},
 "risks":{"R2":"CRITICAL/OPEN","R6":"CRITICAL/OPEN","R1,R3,R4":"HIGH/OPEN","R5":"MEDIUM/OPEN"},
 "reported_decision":"REJECT"}
```

`audit.checks`, `score`, `risks`는 보기 쉽게 줄인 요약입니다. 실제 파일에는 판정마다 사유와 근거 ID가 들어 있습니다.

`policy.py check`를 `--legacy`로 실행했고, 후보 해시가 일치했으며 종료 코드는 3이었습니다. 제가 직접 실행한 테스트나 인프라 조회는 없습니다. 위 검증 조치는 모두 권한 있는 담당자가 수행해야 합니다.

**다음 단계:** 1–4번을 반영해 `plan.md`를 고친 뒤 다시 리뷰를 요청해 주세요. 후보가 바뀌면 새 snapshot을 만들고 리뷰와 감사를 처음부터 다시 진행합니다.
