# 주문 취소 인수인계 예시

주문 취소를 구현한 가상 소스를 바탕으로 작성한 예시다.

결제된 주문을 취소하면 주문 상태를 `CANCELED`로 저장한 뒤 `OrderCanceled` 이벤트를 발행한다. 재고가 실제로 복원되는지 확인하려면 이 이벤트의 구독 등록과 처리기가 필요하다.

첫 파일은 `api/routes.js`의 `registerOrderRoutes`다. `POST /orders/:id/cancel` 요청을 `cancelOrder`에 연결한다.

| 단계 | 전달되는 값과 결과 | 코드 근거 |
|---|---|---|
| 요청 처리 | URL의 `:id`로 주문을 조회한다. 주문이 없거나 상태가 `PAID`가 아니면 409를 반환한다. | `api/routes.js:4`의 `registerOrderRoutes`, `orders/cancel-order.js:2–3`의 `cancelOrder` |
| 상태 저장 | `order.id`의 주문을 `CANCELED`로 변경한다. | `orders/cancel-order.js:4`의 `stores.orders.setStatus` 호출 |
| 이벤트 발행 | 저장 호출이 끝나면 `{ orderId: order.id }`를 발행하고, 발행 호출이 끝나면 204를 반환한다. | `orders/cancel-order.js:5–6`의 `queue.publish` 호출 |
| 소비자 | 합성 소스의 확인 범위는 발행 호출까지다. 재고 복원 방식과 시점은 미확인이다. | `orders/cancel-order.js:5`의 이벤트 이름 `OrderCanceled` |

다음 담당자는 구독 등록에서 `OrderCanceled`를 찾고, 소비자가 받은 `orderId`를 재고 저장 호출까지 추적한다.
