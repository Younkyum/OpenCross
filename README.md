# OpenCross

iOS와 Android를 **모두 네이티브로**, 그러나 **하나의 구조로** 개발하는 Claude Code 플러그인.

피처를 요구하면 iOS(SwiftUI)로 우선 구현하고, 그 산출물인 parity manifest를 기준으로 Android(Jetpack Compose)를 파일 구조·심볼·동작(테스트) 수준까지 동일하게 미러링합니다. 동일성은 에이전트의 성실함이 아니라 **기계 검증**(Python 검증기 + Stop 훅)으로 담보됩니다.

## 설치

```
/plugin marketplace add younkyumjin/OpenCross
/plugin install opencross@opencross
```

## 사용법

| 명령 | 설명 |
|---|---|
| `/opencross:init` | 빈 폴더면 iOS+Android 모노레포 스캐폴딩, 기존 앱 페어면 분석해 `.opencross.json` 역생성 |
| `/opencross:feature <설명>` | 스펙 → iOS 구현 → 빌드 게이트 → Android 미러링 → 빌드 게이트 → 패리티 검증(L3)의 전체 파이프라인 |
| `/opencross:verify [피처]` | 패리티 수동 검사 및 보고 |
| `/opencross:debt` | 패리티 부채(시차 출시 등으로 어긋난 항목) 조회·해소 |

## 문서

- 아키텍처·데이터 계약·검증 수준(L1/L2/L3): 구축 진행 중 — W6에서 완성 예정

## 상태

🚧 초기 구축 진행 중 (autopilot W1)
