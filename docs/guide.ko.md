# Infra Team · 안내

[English](guide.md) · [README](../README.ko.md) · [검증 기록](../VERIFICATION.md) · [변경 기록](../CHANGELOG.md)

## 요청이 처리되는 길

| 요청 | 하는 일 | 메시지 수 |
|---|---|---|
| 빈 요청, "쓰는 게 좋아요?" 같은 질문, 지금 생긴 문제 | 파일을 만들지 않고 답변만 한다: 보낼 수 있는 문장 셋, 추천과 이유, 또는 가장 그럴듯한 원인과 읽기만 하는 확인 명령 | 1~2 |
| "어떻게 구성하면 돼요?"처럼 만드는 방법을 묻는 질문 | 파일 없이 설계를 답변으로 주고, 파일로 받을 때 보낼 문장을 알려 준다 | 1 |
| 설계나 설정 파일의 검토, 구축 전 확인 | 외부인, 운영자, 개인정보 주체, 결과를 믿고 쓰는 사람의 눈으로 한 번 읽고, 고친 파일을 원본 옆에 쓴 뒤 짧게 답한다 | 3 |
| 설계의 보안 감사 | 같은 방법으로 읽고, 파일로 위협 모델을 쓴다 | 3 |
| 웹페이지, 또는 작은 서버로 시험해 볼 앱 만들기 | 파일을 하나씩 쓴 뒤 테스트를 돌리고 브라우저로 열어 보는 검사를 한다 | 5~9 |
| 목표로 하는 설계, 비교, 이전, 장애 분석, 만든 제품의 실제 운영 | 문서를 쓰고 첫 단계에 적용할 파일을 쓴다 | 4~6 |
| `--depth standard`나 `deep`, `--with <관점>`, 또는 팀이나 독립 검토를 요청하는 말 | 아래의 팀이 검토한다 | 6 이상 |

마지막 줄을 뺀 나머지가 기본값 `quick`이며, 에이전트와 내부 기록 없이 한 번에 끝낸다.

스킬은 세션 설정과 관계없이 그 턴 동안 low 추론 강도로 실행된다: 오래 생각해서 풀어야 할 것을 규칙이 이미 담고 있기 때문이다.

다른 강도로 쓰려면 환경 변수 `CLAUDE_CODE_EFFORT_LEVEL`을 정한다.

### 브라우저 확인

빌드는 마지막 파일을 쓴 뒤 `policy.py built`를 실행해 파일을 검사하고, 제품의 테스트를 한 번 돌리고, 컴퓨터에 이미 있는 브라우저(Chrome, Chromium, Edge, Brave)로 페이지를 연다.

브라우저는 화면 없이, 새 임시 프로필로, 네트워크 없이 실행되고 몇 초 뒤 종료되어 지워진다.

서버가 있는 제품은 이 컴퓨터의 빈 포트에서 임시 폴더의 데이터로 띄운다.

휴대폰 크기에서 제품의 주요 기능을 실제로 써 본 뒤, 모든 버튼을 누르며, 양식은 그대로 한 번, 채워서 두 번 보낸다: 두 번째로 쓸 때만 드러나는 오류가 있기 때문이다.

지우는 버튼은 마지막에 누르고, 서버가 키가 든 링크를 출력하면 주최자로 들어가서 누른다.

스크립트 오류, 눌렀을 때 실패하거나 개발자용 오류 문구가 나오는 버튼, 휴대폰보다 넓은 화면, 숨겨야 하는데 보이는 부분, 이름 없는 버튼, 밝은 화면과 어두운 화면에서 읽기 어려운 글자, 다른 사이트로 보내는 요청을 알려 준다.

휴대폰과 컴퓨터 화면을 그림 한 장으로 저장하고, 세션이 답하기 전에 그 그림을 한 번 본다.

그다음 요청한 사람의 눈으로 제품을 살펴, 깨진 곳을 고치고 먼저 아쉬워할 점을 세 가지까지 한 번에 보완한다.

`INFRA_TEAM_BROWSER`에 브라우저 경로를 넣으면 그 브라우저를 쓰고, `off`를 넣으면 이 단계를 건너뛴다.

브라우저가 없거나 Windows이면 답변에 페이지를 열어 보지 않았다고 적는다.

## 팀의 검토 방식

`standard`와 `deep`에서 Infra Team은 설계를 따라 경로를 추적하는 방식으로 검토한다.

아키텍트마다 관점 하나를 맡아, 설계에 적힌 내용만으로 그 관점의 경로를 한 단계씩 따라가고 경로가 어디서 끝나는지 보고한다.

세션은 총괄이다: 아키텍트의 경로를 설계와 대조하고, 남은 관점을 직접 추적하고, 문서를 쓰고, 모든 check를 판정한다.

그다음 스크립트가 모든 인용문을 설계에서 찾아 판정을 도출하므로, 결과는 세션의 자기 요약에 기대지 않는다.

### 관점

| 관점 | 추적하는 경로 | 먼저 판정하는 check |
|---|---|---|
| principal | 요구사항: 명시된 요구사항마다 그것을 충족하는 설계 부분까지 | 모든 check |
| platform | 변경: 설치, 업그레이드, 설정 변경, 노드 교체, 롤백 | G01, G04 |
| network | 패킷: ingress, 서비스 간 통신, DNS, egress, failover | G06 |
| security | 신원: 누가 어떤 자격 증명으로 무엇에 닿고, 읽고, 바꾸는지와 그 기록 | G02, G06 |
| reliability | 장애: 노드, 디스크, zone, 의존 서비스를 잃은 뒤 무엇을 어디서 복구하는지 | G03, G04, G05 |
| gpu | 작업: GPU 스케줄링, 드라이버와 런타임 호환, GPU 장애와 교체 | 프로필 check |
| database | 쓰기: commit, 복제, failover, 스키마 변경, 복원 | 프로필 check |
| storage | 데이터 블록: 쓰기, 복제본 배치, 재구성, 스냅숏, 복원 | 프로필 check |
| cloud | 의존성: 클라우드 서비스, 할당량, zone, 리전 장애와 빠져나갈 길 | 프로필 check |
| cryptography | 키와 인증서: 발급, 사용, 교체, 만료, 유출 | 프로필 check |
| cost | 부하 단위: 무엇을 소비하고 얼마가 들며 증가하면 비용이 어떻게 되는지 | 프로필 check |

platform, network, security, reliability가 기본 팀이다.

나머지 여섯은 프로필이나 `--with <관점>`으로 합류한다.

### 경로의 끝

| 끝 | 의미 |
|---|---|
| LOSS | 데이터가 사라지거나 명시된 목표 안에 복원할 수 없다 |
| BREACH | 설계가 의도하지 않은 주체가 무언가에 닿거나 읽거나 바꾼다 |
| OUTAGE | 서비스가 명시된 가용성을 지키지 못한다 |
| STUCK | 변경을 끝낼 수도 되돌릴 수도 없다 |
| MISS | 명시된 요구사항을 충족하지 못한다 |
| GAP | 설계가 무슨 일이 일어나는지 말하지 않는다 |

### 경로가 쓸 수 있는 것

경로는 설계에 적힌 내용과 평범한 사건 하나만 쓴다: 장애 하나, 일상적인 변경 하나, 또는 설계가 언급한 자격 증명 하나의 탈취(설계가 준 권한만 가진 채로)다.

그 밖에 경로에 필요한 것, 예를 들어 다른 주체, 권한, 설계에 없는 설정은 가정이다.

아키텍트가 그 가정을 밝히면 스크립트는 그 경로를 GAP으로 센다.

제품이나 클라우드 서비스의 동작은 가정이 아닌 지식이다.

### 심각도

| 심각도 | 조건 |
|---|---|
| BLOCKER, CRITICAL | 평범한 사건 하나로 경로가 LOSS, BREACH, OUTAGE에 이르고, 그 경로가 무너뜨리는 구체적인 check를 지목한다 |
| HIGH | 설계상 경로가 STUCK이나 MISS로 정해져 있거나, 설계가 통제 자체를 빠뜨렸다 |
| MEDIUM, LOW | 설계가 명시한 줄에서 두 번째 사건이나 가정(`assumes`)이 있어야 하는 경로와 그 밖의 경우로, 설계가 명시한 통제의 세부가 빠진 경우를 포함한다 |

### 발견 사항

발견 사항 하나는 경로 하나이며 JSON 객체 하나로 쓴다.

| 필드 | 내용 |
|---|---|
| `by` | 경로를 제기한 관점 |
| `ends`, `severity` | 위의 끝과 심각도 |
| `checks` | 경로가 판가름하는 check ID |
| `quote` | 설계에서 그대로 복사한 끊김 없는 단어열, 8자 이상 |
| `path` | 계기, 단계, 끝을 25단어 안에서 |
| `assumes` | 경로에 필요하지만 설계에 없는 것 |
| `fix` | 값을 포함한 수정 내용 |
| `fixed` | 작성한 문서에서 그 수정을 담은 단어 |
| `open` | 수정이 명시된 요구사항을 포기하게 될 때 사용자에게 묻는 질문이며, 답변은 그 발견 사항을 고쳤다고 세지 않는다 |

검토 파일에는 발견 사항 말고도 답변에 출력되는 목록이 있다.

| 필드 | 내용 |
|---|---|
| `dropped` | 아키텍트가 추적했지만 나쁘게 끝나지 않는 경로와 추적한 관점, 이유이며, 계획에서는 `fixed`에 그 경로를 막는 문서 문구를 담는다 |
| `decisions` | 계획의 주요 결정 최대 6개이며, 각각 문서에서 줄을 찾고, 두 번 준 결정은 한 번만 남긴다 |
| `next_steps` | 계획에서 다음 단계와 보안 표가 더하는 것 최대 6개와 그 시점이며, 결정처럼 문서에서 찾는다 |
| check의 `reason` | 열린 check면 아직 확인할 것과 확인할 사람, 질문이 이미 묻는 것이면 `asked`이며, 계획의 답변은 그것을 다시 싣지 않는다 |
| `questions` | 사용자만 정할 수 있는 것: `ask`, 문서가 가정한 `default`, 다르면 바뀌는 `if_not`이며, 답변에는 5개까지 보인다 |
| `requirements` | 설계가 R1, C01 같은 ID를 붙인 요구사항과 주장마다 충족하는 설계 문구와 함께 MET, 충족하지 못함을 보이는 발견 사항과 함께 MISS, 또는 GAP |
| `sound` | 위험해 보이지만 명시된 요구사항에 맞는 선택과 그 설계 문구, 이유이며, 문서에서 바꾸지 않는다 |

### 스크립트가 확인하는 것

세션은 발견 사항과 판정을 파일에 쓰고, `policy.py selfcheck`가 그 파일에서 결과를 도출한다.

| 검토 내용 | 스크립트 동작 |
|---|---|
| 발견 사항이 설계를 인용함 | 인용문을 설계에서 찾아 줄 번호를 기록한다 |
| 인용문이 설계에 없음 | 가장 가까운 줄을 보여 주는 검증 오류로 멈추므로, 인용문을 그대로 복사하거나 경로를 GAP으로 끝내야 한다 |
| `assumes`가 있음 | 경로를 GAP으로 세고, 원래 주장한 끝은 `ends_if_assumed`에 남기며, 설계가 명시한 줄이면 많아야 MEDIUM으로 센다 |
| CRITICAL 또는 BLOCKER | LOSS·BREACH·OUTAGE 끝과 G10이 아닌 check가 있어야 하며, 없으면 HIGH로 센다 |
| check가 FAIL | 그 check를 지목하고 무너뜨리는 발견 사항(Critical·Blocker, 또는 STUCK·MISS로 끝나는 HIGH)이 있어야 하며, 없으면 UNKNOWN이다 |
| 설계 check가 PASS | 설계에서 찾은 인용문이 있고 그 check를 지목한 HIGH 이상 발견 사항이 없어야 하며, 아니면 UNKNOWN이다 |
| 구현 check가 PASS | 설계 검토에는 시험, 공식 문서, 승인 기록이 없으므로 UNKNOWN으로 기록한다 |
| G10 | 검토의 판정과 관계없이 Critical 또는 Blocker 발견 사항이 있으면 FAIL, 없으면 PASS로 기록하고, 판정과 다르면 메모를 남긴다 |
| 판정이 없는 그 밖의 check | UNKNOWN으로 기록한다 |
| `fixed`가 있음 | 작성한 문서의 변경 표 아래에서 그 단어를 찾아 줄 번호를, 없으면 수정이 없다는 것을 보고한다 |
| 뺀 경로에 `fixed`가 있음 | 문서에서 그 단어를 찾으며, 답변은 찾은 경로만 문서에 반영한 것으로 보여 준다 |
| 질문이나 결정이 문자열 하나임 | 그 문자열을 질문이나 결정으로 읽고, 읽을 수 없는 항목은 메모로 남긴다 |
| 개정 설계를 씀 | 남은 원본 줄을 세고 사라진 줄 번호를 나열한다 |
| 설계에 ID가 붙은 요구사항이나 주장이 있음 | 각각 추적을 요구한다: MET에는 설계에서 찾은 문구가, MISS에는 검토의 발견 사항이 있어야 하고, 그 밖은 GAP으로 기록하며, 검토가 빠뜨린 ID는 추적되지 않았다고 출력한다 |
| 선택을 건전하다고 적음 | 그 문구를 설계에서 찾고, 같은 줄에 HIGH 이상 발견 사항이 있으면 목록에서 빼며, 작성한 문서가 그 줄을 바꿨으면 표시한다 |
| 모든 검토 | 발견 사항, PASS, 요구사항 추적, 건전한 선택이 인용한 설계 본문 줄을 세고, 아무도 인용하지 않은 줄을 나열한다 |
| 문서 어디에도 구현 check ID가 없음 | 그 check에 검증 표 행이 없다고 보고한다 |

인용문은 그 단어들이 설계에 온전한 단어의 연속으로 나올 때 일치한다.

대소문자, 강조 기호, 따옴표, 목록 표시, 표의 세로줄은 무시하며, 숫자 밖의 구두점도 무시한다.

바뀐 단어, 빠지거나 더해진 단어, 바뀐 숫자나 연산자, 말줄임표, 두 곳에서 이어 붙인 단어는 일치하지 않는다.

어떤 check든 FAIL이면 판정은 REJECT이고, 아니면 CONDITIONAL이다.

자체 검토는 APPROVE를 내지 않는다.

스크립트가 바꾼 판정은 모두 보고서의 `notes`에 남는다.

### 깊이

| 깊이 | 실행 주체 | 결과 |
|---|---|---|
| quick(기본) | 세션 혼자 한 번 | 문서와 답변 |
| standard | 관점마다 아키텍트 하나: 기본 넷, 프로필과 `--with`의 관점 | 자체 검토 |
| deep | standard 팀과 독립 설계 감사자 | 감사자 자신의 근거에 기반한 게이트 보고서 |

deep에서는 새 감사자가 검토, 판정, 아키텍트의 답을 보지 않은 채 같은 설계를 읽는다.

`policy.py assemble`은 위와 같이 검토를 확인한 뒤 모든 게이트를 감사자의 근거로 판정한다.

검토의 Critical·Blocker 발견 사항은 감사자가 같은 check에 이를 때만 G10을 결정한다.

깊이별 실측 비용과 시간은 [VERIFICATION.md](../VERIFICATION.md)에 있다.

### 모드와 문서

모드는 요청 문장에서 고르므로 적지 않아도 되며, 원하는 결과가 다르게 나오면 `/infra-team compare …`처럼 첫 낱말로 적는다.

| 모드 | 요청 | 문서 | 내용 |
|---|---|---|---|
| `build` | 웹페이지, 앱, 스크립트처럼 실제로 돌아가는 것을 만들어 달라는 요청 | 동작하는 파일, 자체 서버가 있으면 `<topic>-design.md`도 | 열면 바로 동작하는 완성된 파일, 바꿔 넣을 예시 값 표시, 휴대폰부터 데스크톱까지 맞는 화면, 키보드와 화면 낭독기 접근, 모든 버튼 동작, 요청이 정한 기술 스택 사용; 문서를 요청하면 띄우는 방법 표와, 실제 운영에 서버가 필요한 제품이면 그 다음 단계 계획을 함께 적음; 답변 끝에는 실제 기능을 추가하거나 컨테이너처럼 다른 방식으로 띄우게 하는 요청 문장을 줌; 작은 자체 서버가 있는 첫 빌드는 내 컴퓨터에서 바로 해 보는 것으로 만듦: 설치할 것 없는 서버 파일 하나, 그 옆에 놓는 플러그인의 시험된 공통 파일, DB 파일 하나, 초대 주소로만 새로 들어오는 가입, 테스트, 백업 명령, 테이블 명세가 든 문서를 주고, 답변 끝에 실제 운영으로 올리는 요청 문장을 줌; 그 요청이나 사용자 수, 부하, 가동 시간을 정한 요청은 팀이 경로를 추적하고 검사한 아래 plan 문서와 배포 파일을 받고, 답변에 스크립트가 완성 여부와 문법을 검사한 파일 수가 나옴 |
| `plan` | 설계할 목표 | `<topic>-design.md` | 가정한 규모와 월 비용을 담은 요약, 다르면 바뀌는 것이 적힌 가정, 구성 그림, 부분마다의 크기와 대안, 처음부터 끝까지 일이 흐르는 과정, 접근과 데이터, 부분별 비용, 구축 순서, 운영, 잘못될 수 있는 일과 시험 방법, 다음 단계, 그리고 설계가 자체 DB 스키마를 정하면 테이블 명세서(타입, NULL, 키, 기본값이 있는 컬럼, 인덱스, 예상 행 수, 개인정보와 보존 규칙) |
| `review`(기본) | 검토할 설계나 변경 | 원본의 확장자를 그대로 쓰는 고친 파일 `<design>-revised`와 짧은 답변 | 발견 사항이 요구하는 곳만 고치고 바뀐 곳을 표시한 파일과 적용하는 순서; 팀 검토에서는 맨 위에 변경 표가 있음 |
| `validate` | 구축 직전의 설계 | review와 같다 | review와 같으며, 구축해도 되는지부터 답한다 |
| `audit` | 설계의 보안 | `<topic>-threat-model.md` | 자산과 신뢰 경계, 허용 흐름과 강제 위치, 위협별 통제 |
| `compare` | 선택할 대안 | `<topic>-adr.md` | 같은 요구사항에 대한 대안 표, 선택, 결정을 뒤집을 조건 |
| `migration` | 시스템 이전 | `<topic>-migration-plan.md` | 단계별 확인과 중단·롤백 조건, 되돌릴 수 없는 지점 |
| `incident` | 분석할 장애 | `<topic>-incident.md` | 시간대를 밝힌 타임라인, 가설과 구분한 확인 사실, 중단 조건이 있는 복구 방안 |

한 요청이 만든 것은 모두 한 폴더에 둔다: 요청이 가리킨 폴더나 제품이 이미 있는 폴더, 없으면 작업 디렉터리 안의 새 폴더 `<topic>`, 작업 디렉터리가 비어 있으면 그 폴더, 홈 디렉터리에서 실행하면 `~/infra-team/<topic>`이다.

개정 설계는 원래 설계 옆에 저장하고, 기존 파일은 덮어쓰지 않는다.

팀 검토에서는 구현 check마다 시험하거나 수집할 것과 통과 기준을 한 행으로 적는다: 검증 표, 또는 설계의 장애와 시험 표나 구축 순서에 둔다.

개정 설계는 발견 사항이 건드리지 않은 줄을 모두 그대로 두며, 팀 검토에서는 스크립트가 사라진 원본 줄을 나열한다.

팀 검토에서 목표만 주어지면 총괄이 열 줄 이하의 같은 기준 설계를 모든 아키텍트에게 보내고, 아키텍트는 그것을 추적해 자기 관점의 변경을 제안하며, 총괄이 설계를 쓰고 발견 사항은 그 설계를 인용한다.

### check와 프로필

| check | 단계 | 대상 |
|---|---|---|
| G01 | 구현 | 필수 구성 및 버전 호환성 |
| G02 | 설계 | 최소 권한 및 보안 설정 |
| G03 | 구현 | 데이터 유실 방지 및 복구 가능성 |
| G04 | 설계 | 업그레이드 실패 복구 및 롤백 |
| G05 | 설계 | 필수 가용성 및 장애 허용 요구 |
| G06 | 설계 | 고객 보안 및 네트워크 정책 |
| G07 | 구현 | 핵심 기술 주장별 근거 |
| G08 | 구현 | 외부 시스템 변경 및 승인 이력 |
| G09 | 설계 | 필수 기능 및 운영 요구 추적 |
| G10 | 설계 | 미해결 Critical 및 Blocker 위험 |

설계 check는 설계 문장만으로 통과하거나 실패할 수 있다.

구현 check는 시험, 공식 문서, 승인 기록이 필요하므로, 설계가 이미 어기지 않는 한 설계 검토에서는 열린 채로 남는다.

프로필은 [default](../skills/infra-team/profiles/default.json), [air-gapped](../skills/infra-team/profiles/air-gapped.json), [financial](../skills/infra-team/profiles/financial.json), [kubernetes](../skills/infra-team/profiles/kubernetes.json), [ai-infrastructure](../skills/infra-team/profiles/ai-infrastructure.json)다.

프로필마다 자기 check를 더하고, `ai-infrastructure`는 gpu 관점도 더한다.

`kubernetes`와 `ai-infrastructure`는 요청에서 고르고, `air-gapped`와 `financial`은 사용자가 지정할 때만 적용한다.

financial은 처방형 통제를 담은 고객 정책 예시이므로 고객과 적용 여부를 확인한다.

## 답변 읽기

한 번에 끝내는 검토는 결론, 잘못된 곳의 줄 번호와 원인과 결과를 고칠 시점별로, 그대로 두어도 되는 것, 먼저 할 일, 세 개 이하의 질문을 쉬운 문장으로 답한다.

고치는 방법은 고친 파일에 있으며, 돌아가는 시스템을 멈추지 않는 순서로 적는다.

고친 파일은 맞는 부분을 그대로 둔다: 설정 파일은 바뀐 곳마다 짧은 주석을 붙여 바로 쓸 수 있는 전체 파일로 주고, 글로 된 설계는 바뀌거나 더한 줄을 표시하고 돌아가는 시스템에 적용하는 순서를 적는다.

한 번에 끝내는 설계는 무엇을 설계했고 월 얼마인지, 주요 결정, 파일, 설계를 가장 크게 바꾸는 질문, 먼저 할 일을 열여섯 줄 이하로 답한다.

이 절의 나머지는 팀의 답변을 설명한다.

팀의 답변은 쉬운 문장 한두 개로 시작하고, 그다음 스크립트가 출력한 블록을 그대로 붙인다.

계획의 블록은 다음 순서다.

1. 문서의 전체 경로
2. 구성 요약: 주요 결정
3. 설계에 미리 반영한 위험: 아키텍트가 추적한 경로 중 스크립트가 문서에서 대책 문구를 찾은 것, 경로마다 한 번
4. 정해 주셔야 할 것: 모든 질문과 문서가 가정한 기본값, 다르면 바뀌는 것
5. 다음 단계와 보안 강화: 다음 단계와 보안 표가 더하는 것과 그 시점
6. 심각한 순서의 남은 위험과 확인 필요 사항: 팀이 스스로 열어 둔 것만, 점검 이름 없이 팀이 쓴 쉬운 문장으로
7. 아키텍트와 경로 수 없이 자체 검토임을 밝히는 상태 줄, 그리고 따로 한 문단으로 둔 다음 단계(명령은 사용자가 입력한 형태 그대로)

아래 예시는 목록마다 일부 줄을 뺐으며, 스크립트는 반영한 것을 다섯 개까지 보이고 나머지 수를 "외 N건" 줄에 적으며, 질문은 모두 보인다.

계획의 답변에는 줄 번호와 검사 기록 경로를 넣지 않으며, 줄 번호는 문서와 검사 기록에 있다.

```text
설계 문서: /work/infra/internal-git-design.md

### 구성 요약
- 제품은 GitLab CE 18.x Omnibus, 단일 VM과 Runner VM 분리
- 복구 목표 RPO 24시간, RTO 4시간 (가정)

### 설계에 미리 반영한 위험 (12)
- 버전 미고정 업그레이드로 필수 정지점 건너뜀 ⇒ 버전 고정과 Upgrade Path 확인을 설계에 넣음
- 백업 tar가 데이터 볼륨을 채움 ⇒ 백업 경로를 별도 볼륨으로 분리하고 경보를 둠
외 7건도 모두 문서에 반영됨

### 정해 주셔야 할 것 (6)
- 사내 감사 정책이 관리자 행위별 감사 이벤트를 의무로 요구합니까? (아래 남은 위험 #1)
- 사용자 수와 저장소 총량은 어느 정도입니까? — 기본값: 200명, 200 GB 이하 — 다르면: VM 크기와 다중 노드 여부가 바뀝니다

### 남은 위험 (2)
- #1 중간 · 설계에 없음: 관리자 권한 오남용 → CE 감사 이벤트가 제한적 → 일부 설정 변경의 행위자를 로그로 특정하지 못함 (가정: 사내 감사 정책이 관리자 행위별 상세 감사 기록을 요구함) ⇒ 애플리케이션 로그의 SIEM 전송을 유지하고, 상세 감사가 의무라면 Premium 전환을 결정한다

판단: 위 기본값과 남은 위험을 받아들이면 이 단계를 만들어도 됩니다. 자동으로 한 검토이므로 운영을 맡을 사람이 최종 확인해야 합니다.

다음 단계: 위 질문에 답해 주시면 문서를 고칩니다. 직접 고친 뒤 다시 검토받으려면 `/infra-team review /work/infra/internal-git-design.md`를 보내세요.
```

검토의 블록은 다음 순서다.

1. 검토한 설계의 경로(개정본을 썼으면 개정본의 경로)
2. 먼저 고칠 것: 지금 설계대로면 깨지는 발견 사항과 그 줄, 짧은 인용, 끝나는 방식, 수정, 그 수정을 담은 개정본 줄
3. 그다음 고칠 것: 두 번째 사건이나 가정이 있어야 하거나 더 가볍게 끝나는 발견 사항
4. 설계에 빠진 것과 아무도 확인하지 못한 check
5. ID가 붙은 요구사항의 원안과 개정본, 일부러 그대로 둔 선택, 구축할 때 확인할 check
6. 정해 주셔야 할 것, 판정, 다음 단계

```text
개정본: /work/session-store/redis-design-revised.md

### 먼저 고칠 것 (4)
| # | 원문 | 무엇이 깨지나 | 고칠 내용 | 개정본 |
|---|---|---|---|---|
| 1 | 32행 `TCP 6379만 허용, 그 외 노드 간 포트는 거부` | 치명 · 서비스 중단: zone-a 장애 → Sentinel 간 26379 투표가 방화벽에 막힘 → 장애 합의와 leader 선출 불가 → 자동 failover가 일어나지 않음 | redis 노드 상호 허용 규칙에 TCP 26379를 추가한다. | 51행 |
| 4 | 47행 `기존 '/var/lib/redis' 데이터 디렉터리를 그대로 사용해` | 높음 · 변경·롤백 불가: 업그레이드 뒤 7.2.5가 새 형식 RDB를 기록 → 6.2.14가 읽지 못함 → 무손실 15분 롤백 불가 | 업그레이드 전 6.2 RDB를 보관하고, 24시간 동안 6.2.14 대기 노드를 롤백 원본으로 쓴다. | 사용자 결정 필요 |

### 그다음 고칠 것 (4)
| # | 원문 | 무엇이 깨지나 | 고칠 내용 | 개정본 |
|---|---|---|---|---|
| 7 | 41행 `zone-c 노드에서 cron이 10분마다` | 중간 · 설계에 없음: zone-c 장애로 백업이 멈춤 → 이어서 tier 전체를 잃으면 손실 범위 초과 (가정: zone-c 장애 뒤 두 번째 장애가 일어난다) | 현재 replica 중 하나에서만 백업을 실행하고, 20분 넘게 업로드가 없으면 알린다. | 70행 |

### 요구사항: 원안과 개정본
| 요구사항 | 원안 | 개정본 |
|---|---|---|
| R1 (가용성): 단일 zone 장애 시 30초 이내에 자동… | 미충족 (#1, #2) | 수정 문구 있음, 51, 7행 |
| R4 (변경): 버전 업그레이드는 쓰기 중단 30초 이내의 rolling… | 미충족 (#4, #2) | 사용자 결정 필요 |

### 일부러 그대로 둔 것 (4)
- 22행: 재생성 가능한 세션 데이터이고 손실 허용 30분이라 RDB 5분 주기와 10분 업로드로 충분합니다.

### 정해 주셔야 할 것 (6)
- 대기 노드 1대와 동기화 도구 운영을 감수할지, 아니면 롤백 때 업그레이드 이후 세션 손실을 허용하도록 롤백 요구를 완화할지 정해 주세요. (아래 남은 위험 #4)

판단: '먼저 고칠 것' 4건을 고치기 전에는 이대로 만들면 안 됩니다. 자동으로 한 검토이므로 운영을 맡을 사람이 최종 확인해야 합니다.

다음 단계: 문서를 고친 뒤 다시 검토받으려면 `/infra-team review /work/session-store/redis-design-revised.md`를 보내세요.
```

검사 기록은 세션의 scratch 디렉터리에 남고, 답변에는 그 경로를 적지 않는다.

검사 기록에는 줄 번호가 붙은 발견 사항, 판정, 스크립트 메모, 세션이 쓴 검토 원문이 들어 있다.

## 설치

최신 Claude Code 또는 Codex CLI가 필요하다.

정책 검사기(`policy.py`)와 설치기는 Python 3.9 이상, `validate.py`·`codex_review.py`·`run_eval.py`와 테스트는 Python 3.11 이상이 필요하다.

설치기와 검사기는 macOS, Windows 네이티브, Linux, WSL에서 Python 표준 라이브러리만 쓴다.

### Claude Code 플러그인

저장소 루트는 Claude Code 플러그인이자 마켓플레이스이며, `.claude-plugin/plugin.json`이 플러그인을, `.claude-plugin/marketplace.json`이 목록을 담는다.

Claude Code 안에서 다음 명령을 실행한다:

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

Claude Code 2.1.275 이상에서는 `/plugin install infra-team --marketplace MSeokPark/infra-team` 한 줄로도 설치된다.

`/infra-team <인자>`로 호출하며, 같은 이름의 다른 스킬이 있으면 `/infra-team:infra-team <인자>`로 호출한다.

에이전트는 `agents/`에서 자동으로 찾으며, `infra-team:infra-security-architect`, `infra-team:infra-design-auditor`처럼 플러그인 접두어가 붙는다.

플러그인 에이전트에는 `permissionMode`가 없으며(Claude Code가 무시한다), 읽기 전용은 각 에이전트 파일의 `tools: Read, Grep, Glob`로 강제한다.

업데이트와 제거는 `/plugin`으로 한다.

### Codex와 오프라인 Claude Code

저장소를 복제하거나 [릴리스](https://github.com/MSeokPark/infra-team/releases)에서 ZIP을 내려받는다.

`--platform codex`는 Codex 설치 경로이며 `adapters/codex/`의 역할을 복사한다.

`--platform claude`는 오프라인이나 폐쇄망용으로 `agents/`의 에이전트를 복사하며, 이때 스킬은 `/infra-team`으로 호출하고 에이전트는 `infra-design-auditor`처럼 접두어 없는 이름을 쓴다.

```bash
git clone https://github.com/MSeokPark/infra-team.git infra-team
cd infra-team
python3 scripts/validate.py --package
python3 scripts/install.py install --platform codex --dry-run
python3 scripts/install.py install --platform codex
python3 scripts/install.py install --platform claude    # 오프라인·폐쇄망 Claude Code 전용
```

Claude 설치 방법은 하나만 쓴다.

같은 설정 디렉터리에 플러그인이 설치되어 있으면 스크립트는 Claude Code 설치를 거부하므로, 먼저 `/plugin uninstall infra-team`을 실행하거나 플러그인만 쓴다.

기본은 사용자 범위이며 총괄, 기본 아키텍트 넷, 감사자, 전문가 여섯을 등록한다.

`--core-only`는 전문가를 빼고 등록한다.

전문가가 설치되지 않은 프로필이나 `--with` 관점은 총괄이 혼자 다루며 보고서에 그렇게 적힌다.

저장소 하나에만 설치하려면 `--scope project --root /path/to/target-repository`를 붙인다.

root는 미리 있어야 한다.

`install --repair`는 중단된 설치를 복구한다.

설치나 업데이트 뒤에는 새 세션을 연다.

| 플랫폼 | 사용자 스킬 | 사용자 에이전트 | 프로젝트 경로 |
|---|---|---|---|
| Claude Code(스크립트) | `~/.claude/skills/infra-team/SKILL.md` | `~/.claude/agents/infra-*.md` | `.claude/skills/infra-team/`, `.claude/agents/` |
| Codex | `~/.agents/skills/infra-team/SKILL.md` | `~/.codex/agents/infra-*.toml` | `.agents/skills/infra-team/`, `.codex/agents/` |

`--root`가 없으면 사용자 범위는 `CLAUDE_CONFIG_DIR`와 `CODEX_HOME`을 따른다.

Codex 사용자 스킬은 `~/.agents/skills/` 아래에 남는다.

Codex 프로젝트 에이전트는 설정과 겹치는 에이전트 정의를 확인한 신뢰할 수 있는 저장소에서만 연다.

프로젝트마다 범위를 하나만 써서 정의 충돌을 피한다.

[Claude 스킬](https://code.claude.com/docs/en/skills), [Claude 서브에이전트](https://code.claude.com/docs/en/sub-agents), [Claude 플러그인](https://code.claude.com/docs/en/plugins), [Codex 스킬](https://learn.chatgpt.com/docs/build-skills), [Codex 서브에이전트](https://learn.chatgpt.com/docs/agent-configuration/subagents)를 참고한다.

## OS와 클라우드 환경

| 환경 | 실행과 설치 |
|---|---|
| macOS, Linux | `python3`와 해당 호스트에 설치한 CLI를 쓴다. |
| Windows 네이티브 | PowerShell에서 아래 `py -3` 예시를 실행한다. 사용자 경로는 `%USERPROFILE%`에서 시작한다. |
| WSL | `python3`를 쓰고 배포판 안에 Linux CLI를 설치한다. |
| Red Hat, Azure Linux | 설치 항목의 Python 요구를 충족하는 인터프리터를 쓴다. 기본 Python이 오래되었으면 `python3.11`처럼 명시해 호출한다. |
| Azure VM과 기타 클라우드 | RHEL, Azure Linux, Ubuntu, Windows 등 게스트 OS의 절차를 따른다. 클라우드 SDK는 필요 없다. |

```powershell
py -3 scripts/validate.py --package
py -3 scripts/install.py install --platform codex --dry-run
py -3 scripts/install.py install --platform codex
py -3 scripts/install.py status --platform codex
```

Windows에서는 나머지 예시의 `python3`를 `py -3`이나 사용 가능한 Python 실행 파일로 바꾼다.

프로젝트 설치에서는 `--root`에 프로젝트 이름이나 경로를 주고, 공백이 있으면 따옴표로 감싼다.

같은 대상 디렉터리에 Windows 네이티브와 WSL 설치를 섞지 않는다.

스킬 파일, 정책 규칙, 프로필 로직은 플랫폼에 무관하다.

호스트 CLI와 그것이 강제하는 통제는 그 OS 지원에 달려 있다.

CI는 Windows 네이티브, macOS, Ubuntu에서 설치와 인증 없는 Claude Code·Codex 탐색을 확인한다.

Debian, Fedora, Red Hat UBI 8·9·10, Azure Linux 3, Amazon Linux 2023, Alpine 컨테이너에서도 패키지와 설치기 테스트를 실행한다.

컨테이너 통과는 Python 패키지와 수명 주기의 호환성을 뜻하며, 그 배포판에서 인증된 에이전트 실행을 뜻하지는 않는다.

## 읽기 전용으로 실행

목표와 중요한 제약을 주거나 설계 파일을 가리킨다.

| 요청 | 인자 예시 |
|---|---|
| 새 설계 | `plan 복구 목표 30분인 사내 API 인프라를 설계해줘.` |
| 기존 설계 | `review --profile kubernetes docs/upgrade.md` |
| 한 주제 중심 설계 | `migration --with database docs/postgres-16-upgrade.md` |
| 독립 감사 | `review --depth deep docs/upgrade.md` |

**Claude Code** · 대상 디렉터리에서 전용 세션을 연다.

```bash
claude --permission-mode plan --strict-mcp-config --allowedTools "Read,Grep,Glob,Agent,Write,Bash(python3 -B *)"
```

그다음 `/infra-team review docs/upgrade.md`를 입력한다.

아키텍트는 `tools` 필드로 Read, Grep, Glob만 받는다.

세션은 문서, 검토 파일, 보고서를 쓰며, 필요한 셸 명령은 내장 검사기를 위한 `python3 -B …`뿐이다.

Claude Code 결과는 자체 검토이거나 deep에서는 자기 증명 게이트 보고서이며, 최고 판정은 CONDITIONAL이다.

**Codex** · 읽기 전용 상위 세션을 연다.

```bash
codex --sandbox read-only --ask-for-approval never --disable apps --disable plugins
```

스킬 선택기에서 `infra-team`을 고르거나 `$infra-team review docs/upgrade.md`를 입력한다.

읽기 전용 샌드박스에서는 스킬이 검토를 표준 입력으로 검사기에 넘기고 파일을 쓰지 않은 채 보고서를 출력한다.

권한 선택기가 있는 클라이언트에서는 위임 전에 Read only를 고른다.

세션의 샌드박스와 승인 설정은 서브에이전트에도 적용된다.

네이티브 역할 파일은 지원되는 기능을 끄지만, 상위 샌드박스나 상속된 MCP 서버를 덮어쓸 수는 없다.

조직의 읽기 전용 MCP 설정이나 쓰기 가능한 서버와 hook이 없는 전용 환경에서 시작한다.

내장 역할 파일은 `hooks`, `apps`, `plugins`, `memories`를 끄며, 역할이 파일을 읽도록 `shell_tool`은 켜 두고 상위 읽기 전용 샌드박스가 쓰기를 막는다.

관리형 설치에서는 허용된 읽기 전용 프로필이나 승인 모드를 쓴다.

[Codex 권한](https://learn.chatgpt.com/docs/agent-approvals-security)을 참고한다.

에이전트 프롬프트와 파일 시스템 통제는 강제 범위가 다르다.

이 워크플로는 인프라 접근이나 구현을 허가하지 않는다.

## 보고서 직접 확인

```bash
python3 scripts/validate.py route migration --depth standard --profile kubernetes --with database
python3 scripts/validate.py check report.json --profile kubernetes --candidate candidate.md
```

`route`는 모드, 깊이, 프로필에 맞는 팀을 출력한다.

`check`는 deep 검토가 저장하는 게이트 보고서의 판정을 다시 도출한다.

| 판정 | 의미 | 종료 코드 |
|---|---|---|
| APPROVE | 모든 게이트가 인정된 근거로 통과하고, 감사 점수가 90 이상이며, 런타임 증적이 실행을 입증한다(Codex 전용) | 0 |
| CONDITIONAL | 실패는 없지만 근거, 검토, 감사, 출처 증명이 남아 있다 | 2 |
| REJECT | 반례로 게이트가 실패했거나 감사 점수가 75 미만이다 | 3 |

종료 코드 1은 기재된 판정이 계산된 판정과 다르다는 뜻이고, 4는 입력 오류다.

`selfcheck`와 `assemble`은 판정을 출력하면 판정과 관계없이 0으로 끝나므로, 끝난 실행이 오류로 보이지 않는다; 입력 오류만 4로 끝나고, 판정은 답변과 저장된 보고서에 있다.

게이트 보고서에서 감사가 FAIL로 표시한 check에는 반례가 필요하다: 그 check의 CONTRADICTED 근거, 또는 그 check의 VERIFIED·DOCUMENTED 근거와 함께 인용한 HIGH·CRITICAL·BLOCKER OPEN 위험이다.

INFERRED나 UNKNOWN 근거만으로 연 위험은 반례가 아니라 공백이며, G10은 CRITICAL·BLOCKER 위험만 받는다.

그렇지 않으면 검증기가 FAIL을 UNKNOWN으로 낮추고 "Unsupported FAIL downgraded to UNKNOWN: <check>" blocker를 남긴다.

근거가 없으면 FAIL이 아니라 UNKNOWN이다.

스키마 1 보고서(Claude Code 경로)는 자기 증명이므로 CONDITIONAL로 제한되며, `structural_decision`이 제한 전 판정을 보여 준다.

검사기는 근거의 진위가 아니라 일관성을 확인한다.

직접 쓰는 보고서는 [게이트](../skills/infra-team/references/decision-gates.md), [보고서 계약](../skills/infra-team/references/report-format.md), [양식](../skills/infra-team/templates/)을 참고한다.

[예시 판정](../examples/decision.json)과 [예시 후보](../examples/candidate.md)로 시험할 수 있으며, 기대 결과는 CONDITIONAL이다.

```bash
python3 scripts/validate.py check examples/decision.json --profile default --candidate examples/candidate.md
python3 scripts/validate.py check examples/blocked-review.json --profile default --candidate examples/blocked-candidate.md --format markdown
```

두 번째 예시는 종료 코드 3으로 끝나며, JSON 출력의 `next_actions`와 같은 조치 목록을 출력한다.

## 런타임 증적을 갖춘 Codex 승인

로그인한 Codex CLI가 있는 저장소 체크아웃에서 실행한다.

검증된 경로는 Codex 0.171.0으로 시험했다.

실행기는 Python 3.11 이상이 필요하다.

```bash
python3 scripts/codex_review.py examples/synthetic-ready.json --profile default --candidate examples/synthetic-ready.md
```

기존 후보 파일과 승인 범위, 검토 경로, 근거를 담은 보고서를 준다.

실행기는 그 입력을 Codex로 보내므로 설정한 모델에 보내도 되는 자료만 쓴다.

후보 해시를 확인하고, 도구의 네트워크 접근을 끈 임시 읽기 전용 세션을 열어 설계 검토와 감사를 서로 다른 턴에서 실행한다.

네이티브 스레드 ID, 역할과 상위 메타데이터, 성공적인 완료를 Codex에서 직접 확인한다.

게이트 판정은 독립 감사자의 출력에서 가져오며, 보고서, 런타임 증적, 검증 결과를 표준 출력으로 내보낸다.

스키마 2 보고서의 `APPROVE`에는 확인된 증적이 필요하다.

모델이 보여 준 작업 경로만으로는 승인이 막힌 채로 남는다.

작성자의 근거 등급을 보지 않는 독립 감사자가 근거 ID별 등급과 8개 항목 점수를 낸다.

최종 등급은 작성자와 감사자 중 낮은 쪽이고, 기준 점수는 감사자의 점수(`audit.score`)이며, 작성자의 `score`는 `claimed_score`로 보고된다.

90~100점은 모든 필수 게이트를 충족할 때만 승인 대상이다.

75~89점은 CONDITIONAL로 남고 75점 미만은 REJECT다.

보관한 결과를 다시 확인하려면 출력의 `report`와 `runs`를 따로 저장하고 `scripts/validate.py check report.json --profile default --candidate candidate.md --runs runs.json`을 실행한다.

서명되지 않은 증적을 다시 확인하는 것은 무결성 확인일 뿐 승인을 주지 않는다.

예시 결과는 실제 감사자에 따라 달라지며 운영 시스템에 대해 아무것도 말하지 않는다.

2026-12-07 실행에서는 모든 게이트가 통과했지만 작성자가 98점을 주장한 것을 감사자가 71점으로 매겨 REJECT였다.

## 업데이트와 제거

Claude Code 플러그인은 `/plugin`으로 업데이트하거나 제거한다.

업데이트는 새 세션부터 적용되고, 이전 버전으로 실행 중인 세션의 답변은 새 버전이 설치되어 있다고 끝에 알려 준다.

스크립트 설치는 원래 설치와 같은 플랫폼, 범위, root를 쓴다.

업데이트 전에 원하는 릴리스를 체크아웃한다.

```bash
python3 scripts/install.py status --platform codex
python3 scripts/install.py update --platform codex --dry-run
python3 scripts/install.py update --platform codex
python3 scripts/install.py uninstall --platform codex --dry-run
python3 scripts/install.py uninstall --platform codex
```

소유권 manifest와 파일 체크섬은 설치기가 쓰지 않은 파일을 보호하고, 소유하지 않은 대상 경로, symlink, 로컬 수정, 관리 대상 스킬 안의 추가 파일을 거부한다.

확인이 실패하면 로컬 작업을 보존하고 원래 릴리스와 맞춘 뒤 다시 시도한다.

일반적인 쓰기 실패는 롤백을 일으킨다.

프로세스가 갑자기 끝났다면 보고된 경로를 확인하고 원래 패키지나 백업에서 복구한 뒤 다시 시도한다.

설치기는 런타임 설정이나 관련 없는 에이전트 파일을 바꾸지 않는다.

## 개발과 배포

```bash
python3 scripts/render_adapters.py --check
python3 scripts/check_doc_style.py
python3 scripts/validate.py --package
python3 -m unittest discover -s tests -v
```

`policy.py`가 관점, 끝, 규칙, 답변 형식의 단일 원천이다.

`render_adapters.py`는 그것으로 `agents/`와 `adapters/codex/`의 에이전트 파일과 `references/`의 지시문 세 개를 쓰며, `--check`는 하나라도 낡으면 실패한다.

`check_doc_style.py`는 문서가 한 줄에 한 문장인지 확인하며, `validate.py --package`도 이를 실행한다.

[evals/](../evals/README.md)의 행동 평가는 로그인한 Claude Code CLI로 결함을 심은 설계에 스킬을 실행하고, 심은 결함마다 채점한다.

릴리스마다 `VERSION`, Git 태그, ZIP 파일 이름에 같은 버전을 쓴다.

`python3 scripts/set_version.py <버전>`이 `VERSION`, `SKILL.md`, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`에 버전을 쓰며, CI는 `set_version.py --check`를 실행한다.

릴리스 전에 `python3 scripts/update_versions.py`도 실행한다: 자주 쓰는 소프트웨어의 지원 중인 버전을 endoflife.date와 GitHub에서 받아 `references/versions.md`에 쓰고, 설계는 웹 검색 대신 이 표를 읽으며, `--check`는 표가 60일보다 오래되면 실패한다.

`base/`의 운영 파일이나 그 버전을 바꾸면 `python3 scripts/try_ops.py`를 실행한다: Docker 안의 우분투 서버 두 대에 설치하고, 사이트, 컨테이너, 서버, 백업을 일부러 망가뜨려 어떤 알림이 오는지 확인하며, 20분쯤 걸리고 띄운 것은 지운다.

`base/host.sh`를 바꾸면 `python3 scripts/try_host.py`를 실행한다: Docker 안의 우분투와 데비안 서버 네 종류에 예제 앱을 올리고, 다른 컴퓨터에서 어느 포트가 열리는지, 잘못된 새 버전이 되돌아오는지, 재시작 뒤에도 켜지는지 확인하며, 15분쯤 걸리고 띄운 것은 지운다.

아카이브에는 릴리스용 빌드 단계가 필요 없다.
