package sample.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Profile("orm")
class JpaCancellation implements CancellationService {
    private final Orders orders;
    private final ApplicationEventPublisher events;

    JpaCancellation(Orders orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public boolean cancel(long id) {
        Order order = orders.findById(id).orElse(null);
        if (order == null || !order.cancelPaid()) return false;
        events.publishEvent(new OrderCanceled(id));
        return true;
    }
}
