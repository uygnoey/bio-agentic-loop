# 사용자 매뉴얼

> 언어: [English](./USER_MANUAL.md) · **한국어** · [인덱스로](./INDEX.ko.md)

이 매뉴얼은 최종 사용자가 Bio ML Agentic Loop 웹 앱을 사용하는 방법을 설명합니다. 소스:
`frontend/app/page.tsx`, `frontend/components/*`.

## 시작 전에 — 이 앱이 알려주는 것(그리고 알려주지 않는 것)

홈 화면에는 항상 보이는 **Interpretation boundary(해석 경계)** 카드가 있습니다. 먼저 읽으세요:

- 에이전트는 **후보 가설 엔진**입니다. 출력은 **생물학적 증거가 아니라 반박 가능한 후보**입니다.
- 모든 가설은 **falsifier** — 어떻게 틀렸다고 판정할지 — 를 가집니다.
- 이 앱은 질병/약물/pathway 결론을 내지 않으며 외부 생물학 DB에 연결하지 않습니다. 모든 것은 로컬
  픽스처 코퍼스에서 결정론적으로 실행됩니다.

## 1. 앱 열기

`http://localhost:3000`을 엽니다. 다음이 보입니다:

- 제목과 루프의 6단계가 있는 헤더.
- **Interpretation boundary** 카드.
- 나란히 놓인 두 패널: **New research objective**(폼)와 **Existing objectives**(선택기).

## 2. 연구 목표 생성

**New research objective** 폼에서 다음을 입력합니다:

| 필드 | 필수 | 입력 내용 |
|---|---|---|
| Research question | 예 | 루프가 후보를 생성하길 원하는 대상. |
| Success criteria | 예 | 유용한 후보 가설 집합의 모습. |
| Exclusion scope | 아니오 | 범위 밖으로 둘 대상/종/assay. |
| Falsification rule | 예 | 후보가 틀렸다고 간주되는 조건. |

**Falsification rule**은 필수입니다 — 해석 경계를 강제합니다. 필수 필드를 비워 두면 인라인 피드백이
표시됩니다(백엔드도 400으로 거부). **Create objective**를 클릭하면 새 목표가 선택기에 나타나고
자동으로 선택됩니다.

## 3. 목표 선택

**Existing objectives**에서 임의의 목표를 클릭해 선택합니다. 각 행에는 질문, 상태 배지(`draft` /
`running` / `done` / `failed`), 라운드 수가 표시됩니다. 선택한 목표의 질문과 상태가 아래에 라운드
컨트롤과 함께 표시됩니다.

## 4. 루프 라운드 실행

선택한 목표 아래에 **Round** 컨트롤이 보입니다:

- 어떤 라운드를 볼지 고르는 **Round** 드롭다운(라운드 실행 전에는 비어 있음).
- **Run first round**(라운드가 있으면 **Run next round**) 버튼.

클릭하면 버튼이 **Running 6 stages…** 로 바뀌고 파이프라인을 설명하는 상태 줄
(Objective → Evidence → Hypothesis → Critic/Rank → Validation → Analysis)이 표시됩니다. 라운드는
백엔드에서 동기적으로 실행되며, 끝나면 가장 최신 라운드가 선택되고 6단계 레일이 나타납니다.

> 라운드가 실패하면 라운드가 failed로 표시되었다는 빨간 경고가 보이며, 커밋된 부분 산출물은 여전히
> 표시됩니다.

## 5. 6단계 레일 읽기

레일은 단계당 하나의 탭으로 구성되며, 각 탭은 선택한 라운드의 실제 산출물을 보여줍니다:

1. **Objective** — 정규화된 연구 질문, 성공 기준, 제외 범위, 반증 규칙과 함께 모든 하위 산출물이
   반박 가능한 후보라는 안내.
2. **Evidence** — **Evidence Ledger** 테이블: claim, source(provenance 링크가 있으면 링크), species,
   assay, confidence(백분율), 그리고 contradiction. 종/세포주/assay가 다르면 설계상 별도 행이며,
   confidence는 생물학적 결론이 아니라 코퍼스 신호입니다.
3. **Hypothesis** — 생성된 모든 후보(5개 이상). 각 카드는 mechanism sketch, expected readout,
   validation path, 선택적 uncertainty note, 그리고 항상 존재하는 **Falsifier** 블록을 보여줍니다.
4. **Critic / Rank** — 유지된 후보(Rank 1–3)와 투명한 **점수 분해**(novelty, testability,
   plausibility, confounder risk, cost, 각각 부호 있는 가중치 표시), 그리고 탈락 사유와 함께 탈락한
   후보. 보드는 문헌 수가 의도적으로 항이 아님을 명시합니다.
5. **Validation Plan** — 유지된 후보별: readout, control, method, success threshold, failure
   threshold. 계획이 없는 후보는 "Idea only"로 표시됩니다.
6. **Analysis / Update** — 계획된 후보별: **verdict** 배지(Supported / Partially supported /
   Refuted / Needs more), 해석, 선택적 실패 사유와 수정 후보, 그리고 다음 라운드를 구동할
   **Next-round rule**.

## 6. 가설과 falsifier 살펴보기

Hypothesis 및 Critic/Rank 탭에서 각 후보 카드는 항상 "Falsifiable candidate · not evidence" 배지와
**Falsifier — how this would be judged wrong** 블록을 보여줍니다. 이것이 핵심 해석 경계이며 모든
가설에 존재합니다.

## 7. 다음 라운드 실행 (닫힌 루프)

다시 **Run next round**를 클릭합니다. 백엔드는 이전 라운드의 next-round 규칙과 refuted 가설을 읽어
이전에 실패한 후보를 거르고 recovery 후보를 섞습니다. 그러면 **Closed loop** 비교 상자가 다음을
보여줍니다:

- 두 라운드 간 **후보 집합이 바뀌었는지** 여부.
- **이월된 next-round 규칙**.
- **이번 라운드에 새로 등장한** 후보와 **더 이상 유지되지 않는** 후보.

언제든 **Round** 드롭다운으로 라운드 간 전환하여 산출물을 비교할 수 있습니다.

## 8. 볼 수 있는 오류

| 메시지 | 의미 |
|---|---|
| "Network error: could not reach the backend API. Is it running?" | `NEXT_PUBLIC_API_BASE`의 백엔드에 도달 불가 — 실행하세요. |
| "A falsification rule is required…" | 필수 필드가 비어 있음; 채우세요. |
| "This round is marked failed…" | 단계가 실패함; 부분 산출물은 보존되어 표시됩니다. |
| "Could not load objectives from the backend." | 목표 목록 요청 실패; 백엔드를 확인하세요. |
