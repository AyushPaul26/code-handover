export function CancelButton({ orderId }) {
  async function cancel() {
    const response = await fetch(`/web/orders/${orderId}/cancel`, { method: "POST" });
    if (!response.ok) throw new Error("주문 취소 실패");
  }
  return <button onClick={cancel}>주문 취소</button>;
}
