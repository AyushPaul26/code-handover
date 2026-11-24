# 주문 취소 버튼을 누르면 어느 주문이 바뀌나?

서로 다른 파일을 대조하는 방법을 보여주는 **가상 소스 예시**다. 아래 발췌는 설명용이며 실제 프로젝트 실행 결과는 인수 시험에서 별도로 기록한다.

**답.** 이 예시에서 주문 ID 42의 취소 요청은 `PAID` 상태인 같은 ID의 행만 `CANCELED`로 변경한다. 서비스는 갱신 건수가 1인지 확인한다.

| 먼저 열 위치 | 코드 발췌 | 다음 파일로 넘어가는 근거 |
|---|---|---|
| `order.html` | `<form method="post" th:action="@{/orders/{id}/cancel(id=${order.id})}">` | 화면 모델의 ID로 구성한 POST 경로 |
| `OrderController.java` | 클래스의 `@RequestMapping("/orders")`, 메서드의 `@PostMapping("/{id}/cancel")`, `service.cancel(id)` | 클래스·메서드 경로와 동일 ID의 서비스 호출 |
| `OrderService.java` | `if (mapper.cancelPaid(id) != 1) throw new OrderStateException();` | 변경된 행 수로 판단하는 업무 조건 |
| `OrderMapper.java` | `int cancelPaid(@Param("id") long id);` | 인터페이스 `shop.order.OrderMapper`와 메서드 이름 |
| `order-sql.xml` | `<mapper namespace="shop.order.OrderMapper">` 안의 `<update id="cancelPaid">` | XML 파일명이 달라도 namespace와 statement ID가 일치 |
| 같은 statement | `UPDATE orders SET status = 'CANCELED' WHERE id = #{id} AND status = 'PAID'` | 실제 테이블, 변경 컬럼, 현재 상태 조건 |

**다음 확인 지점.** 변경 건수 0은 존재하지 않는 주문과 취소할 수 없는 상태 양쪽에서 나올 수 있다. 예외가 어떤 HTTP 응답으로 바뀌는지는 예외 처리기를 열어 확인한다. 커밋 시점과 재고 복원 여부도 이 발췌에서 결론 내릴 수 없다.

## 같은 질문을 JPA 서비스에서 추적한다면

예를 들어 서비스에서 `order.cancel()`을 발견하면 엔티티 메서드의 상태 조건과 필드 대입을 읽는다. 그다음 `@Table`·`@Column` 또는 XML 매핑으로 테이블과 컬럼을 대조한다. 관리되는 엔티티를 수정하는 경로라면 엔티티 조회와 트랜잭션 범위까지 확인한다. 별도의 `save()` 호출이나 특정 시점의 SQL 실행을 추정해 채워 넣지 않는다.
