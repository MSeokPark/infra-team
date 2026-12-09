# Infra Team

[English](README.md) · [안내](docs/guide.ko.md) · [검증 기록](VERIFICATION.md) · [변경 기록](CHANGELOG.md)

**읽기 전용 인프라 설계와 설계 검토**를 위한 Claude Code 플러그인이자 Codex 스킬이다.

아키텍트 팀이 설계를 따라 변경, 트래픽, 접근, 장애 경로를 추적하고, 내장 스크립트가 모든 발견 사항의 인용문을 설계 원문과 대조하며, 결과로 위치가 확인된 발견 사항, 개정 설계, 검증 표를 갖춘 판정을 받는다.

> **신뢰 경계:** Claude Code에서는 같은 세션이 검토를 쓰고 검사기를 실행하므로, 결과는 **CONDITIONAL**로 제한되는 자체 검토다.
>
> 런타임 증적과 작성자의 근거 등급을 보지 않는 감사자를 갖춘 Codex 검토 실행기만 **APPROVE**에 이를 수 있다.
>
> 스크립트는 발견 사항이 설계에 근거하는지와 판정이 규칙을 따르는지를 확인할 뿐, 인프라가 실제로 동작하는지는 확인하지 않는다.

## 하는 일

목표나 설계 파일을 준다.

```text
/infra-team review docs/redis-sentinel.md
/infra-team k8s 클러스터에 cilium으로 보안 및 모니터링 시스템을 설계해줘
```

아키텍트마다 설계에 적힌 내용만으로 한 종류의 경로를 한 단계씩 따라가고, 경로가 어디서 끝나는지 보고한다:

| 관점 | 추적하는 경로 |
|---|---|
| principal(세션) | 요구사항에서 그것을 충족하는 설계 부분까지 |
| platform | 변경: 설치, 업그레이드, 설정 변경, 롤백 |
| network | 패킷: ingress, 서비스 간 통신, DNS, egress |
| security | 신원: 누가 무엇에 닿고, 읽고, 바꾸는지 |
| reliability | 장애: 무엇을 잃고 어디서 무엇을 복구하는지 |

GPU, database, storage, cloud, cryptography, cost 관점은 프로필이나 `--with <관점>`으로 합류한다.

경로는 LOSS, BREACH, OUTAGE, STUCK, MISS, GAP 중 하나로 끝나며, 설계에 적힌 내용과 평범한 사건 하나만 쓸 수 있다.

경로에 그 밖의 것이 필요하면 가정이며, 스크립트는 그런 경로를 결함이 아니라 GAP으로 센다.

## 스크립트가 강제하는 것

| 규칙 | 효과 |
|---|---|
| 모든 발견 사항은 설계를 인용한다 | 설계의 끊김 없는 단어열이 아닌 인용문은 복사할 가장 가까운 줄과 함께 실행을 멈춘다 |
| Critical은 사건 하나로 유실, 침해, 중단에 이르는 경우다 | 그 밖의 Critical은 HIGH로 센다 |
| FAIL에는 check를 무너뜨리는 발견 사항이 필요하다 | 없으면 UNKNOWN이므로, 세부가 빠졌다는 이유로 설계가 거부되지 않는다 |
| PASS에는 설계 자신의 문장이 필요하다 | 없으면 UNKNOWN이고, 구현 check는 시험과 승인을 위해 열어 둔다 |
| 수정은 작성한 문서에 있어야 한다 | 발견 사항마다 그것을 고친 문서 줄을, 없으면 수정이 없다는 것을 보여 준다 |
| 개정 설계는 작성자의 문장을 지킨다 | 바뀌거나 사라진 원본 줄을 나열한다 |

## 예시

스킬의 지시문을 보지 않은 작성자가 쓴 Redis Sentinel 설계에 대한 실행 결과다(줄임):

```text
**REJECT** (self-review; not independently audited, not an approval)

Team: 4/4 architects replied (platform, network, security, reliability)

Findings (8; quotes checked against the design):
- F01 CRITICAL OUTAGE [G05, G06] line 32: zone-a 장애 → 남은 Sentinel이 서로의 26379에 연결 못함 → failover 없음 ⇒ redis 노드 상호 간 TCP 26379 허용 [fixed: line 43]
- F02 CRITICAL OUTAGE [G05] line 20: zone 1개 장애 → 정상 replica 1대 → master가 쓰기 거부(min-replicas-to-write 2) ⇒ min-replicas-to-write 1 [fixed: line 31]
- F03 CRITICAL BREACH [G02, G06] line 37: app 계정 비밀번호 탈취 → FLUSHALL, CONFIG SET, ACL SETUSER 실행 ⇒ app 계정을 자기 key의 read, write, connection 명령으로 제한 [fixed: line 49]
- F04 HIGH STUCK [G04, G09] line 47: 7.2.5 승격 후 롤백 → 6.2.14가 새 RDB를 읽지 못함 → 롤백 불가 ⇒ 6.2 RDB 보존과 롤백 리허설 [fixed: line 67]

Revised design: 8/8 findings fixed in it, 33/37 original lines kept (changed or removed: line 20, 32, 37, 47)
```

심어 둔 결함 4개를 모두 지목하고 설계 줄에서 찾아 고쳤으며, 일부러 건전하게 둔 선택 2개는 그대로 두고 지적하지 않았고, 조정 턴 4번, 입력 토큰 0.38M, 약 4분이 걸렸다.

## 깊이와 비용

| 깊이 | 실행 주체 | 실측(2.0.0, 각 1회) |
|---|---|---|
| quick | 세션이 모든 관점을 혼자 | 입력 토큰 0.28M, 4턴, 약 2.5분 |
| standard(기본) | 관점마다 아키텍트 하나, 그다음 세션 | 0.35~0.39M, 4턴, 약 3~4.5분 |
| deep | standard 팀과 독립 감사자, 게이트 보고서 | 2.0.0에서는 아직 측정하지 않았다 |

입력 토큰은 대부분 캐시 읽기이며, 측정한 컴퓨터에서는 4턴 중 하나가 로컬 hook 재시도였다.

실패한 실행을 포함한 전체 결과는 [VERIFICATION.md](VERIFICATION.md)에 있다.

## 모드

| 모드 | 요청 | 결과 문서 |
|---|---|---|
| `plan` | 설계하거나 구축할 목표 | `design.md` |
| `review`(기본) | 검토할 설계나 변경 | `design-revised.md` |
| `validate` | 구축 직전의 설계 | `design-revised.md` |
| `audit` | 설계의 보안 | `threat-model.md` |
| `compare` | 선택할 대안 | `adr.md` |
| `migration` | 시스템 이전 | `migration-plan.md` |
| `incident` | 분석할 장애 | `incident.md` |

모드와 프로필은 요청에서 추론하며, 옵션으로 명시할 수도 있다.

```text
/infra-team:infra-team plan --depth quick 복구 목표 30분인 사내 API 인프라를 설계해줘.
/infra-team:infra-team review --profile kubernetes docs/upgrade.md
/infra-team:infra-team migration --with database docs/postgres-16-upgrade.md
$infra-team review --depth deep docs/upgrade.md
```

| 옵션 | 값 |
|---|---|
| 깊이 | `quick`, `standard`(기본), `deep` |
| 프로필 | `default`, `air-gapped`, `financial`, `kubernetes`, `ai-infrastructure` |
| `--with` | `platform`, `network`, `security`, `reliability`, `gpu`, `database`, `storage`, `cloud`, `cryptography`, `cost` |

## 쓰지 않는 경우

- 변경을 적용, 배포, 확장해야 할 때: 이 팀은 인프라에 쓰거나 운영하지 않는다.
- 애플리케이션 코드 검토가 필요할 때: 코드 diff가 아니라 인프라 설계를 읽는다.
- Claude Code만으로 승인이 필요할 때: Codex 검토 실행기 `scripts/codex_review.py`를 쓴다.

## 설치

**Claude Code(플러그인):** Claude Code 안에서 다음 명령을 실행한다.

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

**Codex 또는 오프라인 Claude Code:** 체크아웃에서 설치한다.

```bash
git clone https://github.com/MSeokPark/infra-team.git && cd infra-team
python3 scripts/install.py install --platform codex    # 오프라인이면 --platform claude
```

Claude 설치 방법은 하나만 쓴다: 플러그인이 이미 설치되어 있으면 스크립트는 설치를 거부한다.

검사기와 설치기는 Python 3.9 이상, 나머지 도구는 Python 3.11 이상이 필요하다.

설치 뒤에는 새 세션을 연다.

명령은 플러그인에서 `/infra-team:infra-team`, 스크립트 설치에서 `/infra-team`, Codex에서 `$infra-team`이다.

## 1.x에서 올리기

- `--audit`은 계속 동작하며 `--depth deep`을 뜻한다.
- 1.x가 저장한 보고서는 계속 1.x 경로 표로 검사한다.
- 이제 발견 사항에는 설계에서 복사한 인용문이, FAIL에는 check를 무너뜨리는 발견 사항이 필요하다: [변경 기록](CHANGELOG.md)을 본다.

## 더 보기

- [안내](docs/guide.ko.md): 검토 방식, 스크립트가 확인하는 것, OS별 설치, Codex 증적
- [게이트](skills/infra-team/references/decision-gates.md), [보고서 계약](skills/infra-team/references/report-format.md), [평가](evals/README.md)
- 검사: `python3 scripts/validate.py --package && python3 -m unittest discover -s tests`

## 라이선스

[MIT](LICENSE)
