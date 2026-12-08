# 라우팅과 독립 감사

후보를 만드는 역할은 `infra-principal-architect`가 맡는다.

나머지 설계 역할을 병렬로 호출할 수 있으면 동일한 요구와 원자료를 독립적으로 전달한다.

제한에 걸리면 배치를 나누거나 순차 실행한다.

실행하지 못한 필수 역할을 완료 목록에 넣지 않는다.

네이티브 역할이 발견되지 않을 때 범용 역할에 같은 이름을 붙여 대체하지 않는다.

Claude Code에서는 Agent 도구의 해당 역할(플러그인 설치 시 `infra-team:` 접두어 이름)을, Codex에서는 서브에이전트 도구의 해당 custom agent를 명시한다.

| 모드 | Quick 검토 | Standard 추가 검토 | 집중 확인 |
|---|---|---|---|
| plan | platform | network, reliability | 목표, 의존성, 기존안과 최소안 |
| review | platform | security, reliability | 실제 구성, 변경 영향, 운영 근거 |
| audit | security | network, reliability | 보안 통제, 실패 경로, 복구 실증 |
| compare | 없음 | platform, reliability | 현행 포함 기능 동등성, 비용 민감도 |
| migration | platform, reliability | network, security | 이행 순서, 데이터 정합성, 복귀 기준 |
| incident | reliability | platform, network | 타임라인, 증거 강도, 복구 조건 |
| validate | platform | security, reliability | 설계와 구현의 차이, 미실행 테스트 |

Deep은 모든 핵심 설계 역할을 사용한다.

모든 깊이에서 주관 설계와 마지막 독립 감사가 필요하다.

프로필 지정 시 해당 검토 역할과 정책이 추가된다.

`python3 <skill-dir>/scripts/policy.py route <mode> --depth <depth> --profile <profile> [--with <role>]`으로 실제 역할과 템플릿을 출력할 수 있다.

`--with`는 전문가나 설계 역할을 더하며, 보안 중심 설계라면 `--with security`를 쓴다.

전문가 활성화 조건은 GPU/CUDA/서빙 → `gpu`, DB·복제 → `database`, 파일·오브젝트·분산 저장소 → `storage`, 클라우드·하이브리드 → `cloud`, TLS/PKI/KMS/PQC → `cryptography`, 비용·라이선스 민감 → `cost`다.

직접 관련된 전문 영역만 요청하며 활성화 이유를 남긴다.

네이티브 역할은 모두 `infra-<name>-architect` 형태다.

## 감사 요청

후보 문서 바이트의 SHA-256을 계산하고 후보와 함께 보낸다.

실행 환경 제약으로 해시를 만들 수 없으면 결정 검증을 미완료로 둔다.

감사에게 입력 요구사항과 버전, 적용 프로필, 후보, 설계 실행 목록, 출처 원문 및 위험 등록부를 제공한다.

리뷰 점수와 권고 결정은 보내지 않는다.

감사 역할은 후속 요청에서도 설계 작성에 참여하지 않는다.

감사자는 작성자 등급을 보지 않은 채 각 근거의 등급과 8개 항목 점수를 매기며, 최종 등급은 작성자와 감사자 중 낮은 쪽이다.

Codex가 작업 경로만 반환하면 참고용으로 남기고, 승인에는 저장소의 Codex 검토 도구로 수집한 실제 실행 증적을 사용한다.

감사 결과는 `PASS`, `FAIL`, `UNKNOWN`으로 각 조건을 판정한다.

반례에는 근거 ID, 실패 시나리오, 영향, 심각도, 시정 조치와 확인 방법을 포함한다.

FAIL에는 반례가 필요하며, 연결된 CONTRADICTED 근거나, `risks`로 인용한 HIGH 이상 OPEN 위험과 그 check의 VERIFIED 또는 DOCUMENTED 근거가 없으면 검증기가 UNKNOWN으로 낮춘다(G10은 Critical 또는 Blocker 위험만 인정한다).

미실행 테스트로 통과를 요청하거나 근거가 엇갈리면 기록하고 운영 승인을 보류한다.

후보가 바뀌면 이전 감사는 무효다.
