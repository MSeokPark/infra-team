# 승인 점수 / Decision scoring

| 항목 | 배점 |
|---|---:|
| 실현 가능성 및 호환성 | 20 |
| 보안 및 규정 준수 | 20 |
| 가용성 및 복구 | 15 |
| 운영과 유지보수 | 15 |
| 성능 및 확장성 | 10 |
| 기존 시스템 영향 | 10 |
| 비용과 자원 효율 | 5 |
| 검증 가능성 | 5 |

스키마 2에서 각 항목의 점수에는 근거 ID와 산정 이유가 필요하다.

점수를 줄 때는 VERIFIED 또는 DOCUMENTED 자료를 사용한다.

확인되지 않은 항목이나 추론으로만 뒷받침되는 항목에는 점수를 주지 않는다.

| 설계 점수 | 판정 조건 |
|---|---|
| 90–100 | 모든 필수 게이트가 PASS이고 독립 감사와 실행 증적이 유효해야 승인 |
| 75–89 | CONDITIONAL, 보완 전 운영 승인 보류 |
| 0–74 | REJECT |
| 점수 누락 | CONDITIONAL, 점수 근거 보완 필요 |

어느 구간에서도 Hard Gate FAIL이 하나라도 있으면 REJECT다.

필수 UNKNOWN이 하나라도 있으면 APPROVE를 차단한다.

스키마 1은 기존 호출자용 구조 검증으로 유지하며 이 구간 판정을 적용하지 않는다.

**Auditor score / 감사자 점수.** Schema 2 approval uses `audit.score` from the independent auditor, validated against the final (auditor-confirmed) evidence classes; an invalid auditor score blocks approval. The author's `score` is reported as `claimed_score` only. 승인 판단에는 감사자 점수만 사용한다.
