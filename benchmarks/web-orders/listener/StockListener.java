package sample.orders;

import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.event.TransactionPhase;

@Component
class StockListener {
    private final StockGateway stock;

    StockListener(StockGateway stock) {
        this.stock = stock;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void restore(OrderCanceled event) {
        stock.restore(event.orderId());
    }
}
