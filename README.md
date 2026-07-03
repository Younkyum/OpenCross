# OpenCross

iOS와 Android를 **모두 네이티브로**, 그러나 **하나의 구조로** 개발하는 Claude Code 플러그인.

피처를 요구하면 iOS(SwiftUI)로 우선 구현하고, 그 산출물인 **parity manifest**를 계약 삼아 Android(Jetpack Compose)를 파일 구조·심볼·동작(테스트) 수준까지 동일하게 미러링합니다. 동일성은 에이전트의 성실함이 아니라 **기계 검증**(Python 검증기 + Stop 훅)으로 담보됩니다.

## 설치

```
/plugin marketplace add younkyumjin/OpenCross
/plugin install opencross@opencross
```

로컬 저장소에서 직접 설치하려면 경로로도 됩니다: `claude plugin marketplace add <이 저장소 경로>`

## 사용법

| 명령 | 설명 |
|---|---|
| `/opencross:init` | 빈 폴더면 iOS+Android 모노레포 스캐폴딩(greenfield), 기존 앱 페어면 구조를 분석해 `.opencross.json` 역생성(adopt) |
| `/opencross:feature <이름>` | 피처 파이프라인 전체: 스펙 → iOS 구현 → 게이트A → Android 미러링 → 게이트B → 패리티 게이트C → 의미론 감사 → 원자 커밋 |
| `/opencross:verify [피처]` | 패리티 수동 검사·보고 (기본 전체, 레벨은 설정값) |
| `/opencross:debt` | 패리티 부채 조회·해소 (시차 출시 등으로 어긋난 항목 관리) |

## 아키텍처

```
피처 요구
  └─ specs/<feature>.md          플랫폼 중립 스펙 (진실의 원천)
       └─ ios-developer          SwiftUI+MVVM 구현 + XCTest
            └─ parity/<feature>.json    ← iOS의 산출물이자 Android의 계약
                 └─ android-developer   Compose+MVVM 미러링 (manifest 외 파일 생성 금지)
                      └─ check_parity   L1 파일 / L2 심볼 / L3 테스트 실행
                           └─ parity-auditor  의미론 감사 (기계가 못 잡는 동작 차이)
```

### 검증 수준

| 레벨 | 검사 내용 | 실행 시점 |
|---|---|---|
| L1 | manifest에 선언된 파일이 양쪽에 존재 + 미신고 파일 검출 | 항상 |
| L2 | L1 + 타입·함수 심볼이 양쪽 파일에 존재 (단어 경계 매칭) | Stop 훅 (밀리초) |
| L3 | L2 + 동일 시나리오 테스트명 존재 + `xcodebuild test`·`gradlew test` 실제 통과 | `/opencross:feature` 게이트 |

### 파일 분류 — "비대칭은 허용하되, 선언되지 않은 비대칭만 잡는다"

| manifest 분류 | 의미 | 검사 |
|---|---|---|
| `files[]` | 완전 대칭 (구조+심볼+테스트) | 양쪽 존재 + 심볼 + 테스트 |
| `platform_specific[]` | 구조는 대응, 내용은 플랫폼 고유 (햅틱 ↔ 햅틱) | 양쪽 존재만 |
| `platform_only[]` | 한쪽에만 정당하게 존재 (WidgetKit, Live Activities 등) | 해당 쪽 존재 + **reason 필수** |
| 어디에도 없는 파일 | 우연한 드리프트 | `undeclared_file` 위반 |

`platform_only`의 reason 타당성("정말 플랫폼 고유인가, 패리티 회피인가")은 parity-auditor가 감사합니다. 미신고 검사 범위는 피처 디렉토리(iOS `Features/`, Android `features/`)의 소스 파일이며, 스캐폴딩(App.swift, MainActivity.kt 등)은 대상이 아닙니다.

### 하이브리드 강제

- **파이프라인 중** (`.opencross/state.json` 활성): 패리티 위반 시 Stop 훅이 세션 종료를 **블로킹**하고 수정을 지시합니다.
- **평상시**: 위반을 `.opencross/parity-debt.json`에 기록하고 경고만 — 의도적 시차 출시(iOS 먼저)를 허용합니다. `/opencross:debt`로 해소합니다.
- **타 프로젝트**: `.opencross.json`이 없으면 훅은 조용히 통과합니다(no-op).
- **복구**: 세션이 비정상 종료돼 state가 남으면 2시간 후 자동으로 stale 처리됩니다. 즉시 풀려면 `.opencross/state.json`을 삭제하세요.

### 프로젝트 파일

| 파일 | 소유 | 역할 |
|---|---|---|
| `.opencross.json` | 프로젝트 | 소스 루트, scheme/모듈, 검증 수준 등 설정 (`init`이 생성) |
| `parity/<feature>.json` | 파이프라인 | 피처별 파일·심볼·테스트 대응 계약 |
| `specs/<feature>.md` | 파이프라인 | 플랫폼 중립 피처 스펙 |
| `.opencross/` | 런타임 | state.json(파이프라인 상태), parity-debt.json(부채) — 커밋 대상 아님 |

## 요구 환경

- macOS + Xcode (시뮬레이터 1개 이상), [XcodeGen](https://github.com/yonaskolb/XcodeGen) (`brew install xcodegen`)
- Android SDK (기본 경로 `~/Library/Android/sdk` 자동 인식), Java는 Android Studio 내장 JBR 자동 폴백
- Python 3.9+ (macOS 기본 python3로 충분 — 외부 패키지 불필요)

## 살아있는 예제

`demo/`는 이 플러그인 자신이 만든 산출물입니다: `init`으로 스캐폴딩한 DemoApp 모노레포에 counter 피처가 파이프라인 전체(L3 + 의미론 감사)를 통과한 상태 그대로 커밋돼 있습니다. `demo/parity/counter.json`이 manifest 계약의 실물 예시입니다.

## 한계 (v0.1)

- 스택 고정: SwiftUI + Jetpack Compose, 양쪽 MVVM. UIKit/XML 레거시는 미지원
- 심볼 검사는 단어 경계 grep 수준 — 주석 속 동일 단어를 심볼로 오인할 수 있음 (의미론 감사가 보완)
- CI 통합 없음 — 검증은 로컬에서 수행
