# Feature Spec: counter

플랫폼 중립 스펙 — iOS(SwiftUI)와 Android(Jetpack Compose)가 동일하게 구현해야 한다.

## 개요
숫자 카운터. 사용자는 값을 올리고, 내리고, 초기화할 수 있다.

## 상태 (State)
| 필드 | 타입 | 초기값 | 제약 |
|---|---|---|---|
| count | Int | 0 | 0 미만이 될 수 없음 |

## 액션 (Actions)
| 액션 | 동작 |
|---|---|
| increment | count를 1 증가 |
| decrement | count를 1 감소. 단 count가 0이면 0 유지 (클램프) |
| reset | count를 0으로 |

## 화면 구성
- 현재 count를 크게 표시
- 버튼 3개: increment("+"), decrement("−"), reset("Reset")
- 상태는 ViewModel이 소유하고 View/Screen은 구독만 한다 (MVVM)

## 테스트 시나리오
| 시나리오 (snake_case) | 검증 내용 |
|---|---|
| increment_increases_count | 0에서 increment 2회 → count == 2 |
| decrement_decreases_count | count 2에서 decrement 1회 → count == 1 |
| decrement_clamps_at_zero | count 0에서 decrement → count == 0 (음수 금지) |
| reset_returns_count_to_zero | count 5에서 reset → count == 0 |
