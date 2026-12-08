# Infra Team

[English](README.md) · [전체 안내](docs/guide.ko.md) · [검증 기록](VERIFICATION.md) · [변경 이력](CHANGELOG.md)

목표나 설계안을 받아 **읽기 전용 인프라 아키텍처 팀**을 실행하는 Claude Code 플러그인이자 Codex 스킬이다.

기본으로는 선택된 관점마다 페르소나 하나가 병렬로 설계를 검토하거나 계획의 자기 몫을 제안하고, 세션이 그 답을 종합해 실제로 쓸 설계를 쓰며, 내장 검사기가 그 판정을 자체 검토라는 표시와 함께 **CONDITIONAL 또는 REJECT**로 바꿔 지적, 설계만으로 통과할 수 있는 설계 체크, 구현 단계로 넘길 체크를 돌려주며, `--audit`은 독립 감사자와 전체 게이트 보고서를 더하고 `--depth deep`은 도메인 역할마다 에이전트를 따로 실행한다.

> **신뢰 경계:** Claude Code에서는 같은 세션이 보고서를 쓰고 분류하므로 결과는 자기신고이며 최대 **CONDITIONAL**이다.
>
> 런타임 영수증과 작성자 분류를 보지 않는 감사자를 갖춘 Codex 검토 실행기만 **APPROVE**에 도달할 수 있다.
>
> 검사기는 구조와 일관성을 검증할 뿐, 근거의 사실 여부는 검증하지 않는다.

## 언제 쓰는가

사용자가 **목표나 산출물**을 준다: 한 줄짜리 인프라 목표, 설계 문서, 마이그레이션 계획, 매니페스트 폴더 등이다.

팀은 범위를 정하고, 관련된 모든 관점에서 검토한 뒤, 바로 실행할 수 있는 판정을 돌려준다.

다음 경우에 쓴다:

- 새 인프라를 설계하면서 요구사항, 최소 설계, 대안이 필요할 때
- 구현 전에 Kubernetes, 클라우드, 네트워크, 데이터베이스, 스토리지 변경을 검토할 때
- 설계가 구현 준비가 됐는지 게이트별 근거로 확인할 때
- 기술을 비교하거나 롤백 기준이 있는 마이그레이션을 계획할 때
- 기존 시스템의 장애 검토나 위협 모델을 작성할 때

### 쓰지 않는 경우

| 상황 | 대신 쓸 것 |
| --- | --- |
| 변경을 적용, 배포, 확장해야 한다 | 별도 구현 작업; 이 팀은 쓰거나 운영하지 않는다 |
| 애플리케이션 코드 리뷰 | `/code-review` 또는 code-reviewer 에이전트 |
| 제품, 범위, 우선순위 논의 | `dev-team` (PM, Architect, Developer, QA) |
| 반대 관점의 압박이 필요한 애매한 진행 여부 결정 | `council` |
| Claude Code만으로 승인이 필요하다 | Codex 검토 실행기 (`scripts/codex_review.py`) |

## 팀 구성

| 역할 | 에이전트 | 관점 |
| --- | --- | --- |
| 수석 | `infra-principal-architect` | 요구사항, 대안, 트레이드오프, 결정 기록 |
| 플랫폼 | `infra-platform-architect` | Linux, Kubernetes, 컨테이너, Helm, GitOps |
| 네트워크 | `infra-network-architect` | 트래픽, DNS, CNI, 서비스 메시, 분리 |
| 보안 | `infra-security-architect` | 접근, 워크로드 격리, 공급망 |
| 신뢰성 | `infra-reliability-architect` | 가용성, 복구, 용량, 운영 |
| 설계 감사자 | `infra-design-auditor` | `--audit`일 때 설계에 대한 독립적이고 근거 기반인 확인 |

주제에 따라 전문가가 합류한다:

| 전문가 | 에이전트 | 관점 |
| --- | --- | --- |
| GPU | `infra-gpu-architect` | GPU, MIG, CUDA, 모델 서빙 |
| 데이터베이스 | `infra-database-architect` | 호환성, 내구성, 마이그레이션 |
| 스토리지 | `infra-storage-architect` | 오브젝트, 파일, 분산 스토리지 |
| 클라우드 | `infra-cloud-architect` | 클라우드와 하이브리드 아키텍처 |
| 암호 | `infra-cryptography-architect` | TLS, PKI, KMS, PQC 호환성 |
| 비용 | `infra-cost-architect` | TCO, 라이선스, 비용 |

에이전트는 **읽기 전용**이며, 세션과 감사자만 결과 파일을 scratch나 사용자가 지정한 폴더에 저장한다.

플러그인으로 설치하면 에이전트 이름에 `infra-team:infra-design-auditor`처럼 플러그인 접두어가 붙는다.

## 워크플로

1. **페르소나 병렬**: 모드, 깊이, 프로필, `--with`가 고른 관점마다 읽기 전용 페르소나 하나가 설계나 목표를 읽고, 지적, 자기가 맡은 체크의 1차 판정, 계획이면 설계 결정을 200단어 안에서 답하므로 인원은 요청에 따라 하나부터 다섯 이상까지 달라진다.

2. **총괄**: 세션이 설계 줄로 확인되는 지적만 남기고 충돌을 정리하며, principal 관점과 답이 없는 관점을 직접 다루고, 모든 체크를 최종 판정해 실제로 쓸 설계를 쓴다: review면 수정 설계, plan이면 점검한 설계다.
3. **자체 점검**: `selfcheck`가 모든 체크가 판정됐는지 확인하고, 설계 줄이 없는 PASS, 통과한 구현 체크, HIGH 위험이 없는 FAIL을 UNKNOWN으로 바꾼 뒤 자체 검토라는 표시와 함께 판정을 계산한다.
4. **독립 감사 (`--audit`)**: 새 감사자가 검토 결과를 보지 않고 같은 설계를 병렬로 읽어 모든 게이트를 판정하며, 게이트 보고서는 감사자의 근거에 기대고 검토의 Critical 위험은 감사자가 같은 체크에 도달할 때만 인정된다.
5. **역할 (`--depth deep`)**: 선택된 역할마다 에이전트를 따로 실행하고 전체 수동 보고서를 쓴다.
6. **전달**: 판정, 바꿀 점으로 정리한 지적, 통과·실패·미결 설계 체크, 구현 단계에서 확인할 체크, 실제로 쓸 설계를 받는다.

FAIL에는 반례가 필요하다: CONTRADICTED 근거, 또는 해당 check에 연결된 HIGH 이상의 OPEN 위험과 관찰된(VERIFIED 또는 DOCUMENTED) 근거다.

근거가 없거나 미검증이면 FAIL이 아니라 UNKNOWN이다.

검사기는 이 규칙을 강제하며, 1.6.0부터 평가는 건전한 설계가 설계 체크 PASS를 받고 결함을 말로 짚어야 통과로 본다 ([VERIFICATION.md](VERIFICATION.md)).

1.9.0 평가에서 페르소나 셋이 도는 standard 리뷰는 개정 설계까지 조정 턴 4번, 입력 토큰 약 32만~33만 개(대부분 캐시 읽기), 약 2분 반이, 페르소나 하나인 quick 리뷰는 약 28만~29만 개가, 페르소나 넷인 Kubernetes 보안 계획은 5번, 약 41만 개, 약 3분이 들었고 `--audit`은 감사자 하나를 더하며 `--depth deep`은 몇 배 더 든다.

control에서 standard 리뷰의 보안 페르소나는 1.8.0 한 번 실행이 놓친 릴리스 키 선점과 릴리스 출처 부재를 찾았지만, 스킬 없는 Claude Code도 채점을 통과하므로 이는 측정된 이점이 아니라 한 번 실행의 근거이며, 자세한 내용은 [VERIFICATION.md](VERIFICATION.md)에 있다.

설계와 리포트는 사용자가 지정한 폴더에, 지정이 없으면 세션 임시 폴더에 저장되며 기존 파일은 덮어쓰지 않는다.

## 출력 형식

```markdown
## REJECT · review · default profile

Structural decision: REJECT · run provenance: self_attested

### Gates
G03 FAIL — 백업이 데이터와 같은 디스크에만 있음 (E02, R01)
G05 UNKNOWN — 30분 RTO에 대한 복구 시간 측정 없음 (E04)

### Next actions
P0 · G03 · 백업을 별도 스토리지로 이전 · owner: reliability
     acceptance: 새 위치에서 시간 측정한 복구가 RTO를 만족
     rollback: 첫 검증된 복구 전까지 기존 덤프 유지

<details><summary>Report JSON (검사한 그대로)</summary> … </details>
```

| 판정 | 의미 | 종료 코드 |
| --- | --- | --- |
| APPROVE | 모든 게이트가 인정 근거로 통과하고, 감사 점수가 90 이상이며, 런타임 영수증이 실행을 증명한다 (Codex 전용) | 0 |
| CONDITIONAL | 실패는 없지만 근거, 검토, 감사, 출처 중 일부가 아직 없다 | 2 |
| REJECT | 반례가 있는 게이트 실패, 또는 감사 점수 75 미만 | 3 |

종료 코드 1은 보고한 판정과 계산된 판정이 다르다는 뜻이고, 4는 입력 오류다.

## 설치

**Claude Code (플러그인, 권장):** Claude Code 안에서 다음 명령을 실행한다.

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

Claude Code 2.1.275 이상에서는 `/plugin install infra-team --marketplace MSeokPark/infra-team` 한 줄로도 설치된다.

**Codex, 또는 오프라인 Claude Code:** 저장소를 받아 설치한다.

```bash
git clone https://github.com/MSeokPark/infra-team.git && cd infra-team
python3 scripts/install.py install --platform codex    # 오프라인 Claude Code는 --platform claude
```

Claude에서는 한 가지 방법만 쓴다: 플러그인이 이미 설치돼 있으면 스크립트가 설치를 거부한다.

정책 검사기와 설치기는 Python 3.9 이상, 나머지 도구는 Python 3.11 이상이 필요하다.

설치 후에는 새 세션을 시작한다.

## 사용법

옵션 없이 문장만 써도 된다.

모드와 프로필은 요청에서 추론한다.

```text
/infra-team k8s 클러스터에 cilium으로 보안 및 모니터링 시스템을 설계해줘
k8s 클러스터에 cilium으로 보안 및 모니터링 시스템을 설계해줘 /infra-team
```

명령을 앞에 두는 쪽이 확실하다: 문장 끝에 두면 모델이 스킬을 골라 호출하는 방식으로 동작한다.

옵션으로 직접 정할 수도 있다.

```text
/infra-team:infra-team plan --depth quick 30분 RTO인 내부 API 인프라를 설계해줘.
/infra-team:infra-team review --profile kubernetes docs/upgrade.md
/infra-team:infra-team validate --profile air-gapped docs/
$infra-team migration --depth deep docs/postgres-16-upgrade.md
```

Claude Code에서 스크립트로 설치했다면 `/infra-team:infra-team` 대신 `/infra-team`을 쓴다.

| 옵션 | 값 |
| --- | --- |
| 모드 | `plan`, `review` (기본), `audit`, `compare`, `migration`, `incident`, `validate` |
| 깊이 | `quick`, `standard` (기본), `deep` |
| 프로필 | `default`, `air-gapped`, `financial`, `kubernetes`, `ai-infrastructure` |

## 다른 팀과의 관계

| | infra-team | dev-team | council |
| --- | --- | --- | --- |
| 목적 | 근거 게이트 기반 인프라 판정 | 네 관점의 제품·설계 검토 | 반대 관점의 진행 여부 결정 |
| 역할 | 수석, 도메인 아키텍트, 전문가, 감사자 | PM, Architect, Developer, QA | 고정된 회의적 패널 |
| 출력 | 정책 스크립트가 검사한 판정, 게이트 근거, 수정 목록 | 역할별 관점과 종합 | 반대 의견이 붙은 판정 |

`dev-team`으로 제안을 다듬은 뒤, `infra-team`으로 그 인프라가 준비됐는지 판정한다.

## 더 보기

- [전체 안내](docs/guide.ko.md): OS 지원표, 플러그인 구조, Codex 영수증, ECC·BMAD 연계, 배포
- [게이트](skills/infra-team/references/decision-gates.md), [보고서 계약](skills/infra-team/references/report-format.md), [평가](evals/README.md)
- 참조 문서는 한국어가 기준이며, 스킬은 사용자의 언어로 답한다
- 검사: `python3 scripts/validate.py --package && python3 -m unittest discover -s tests`

## 라이선스

[MIT](LICENSE)
