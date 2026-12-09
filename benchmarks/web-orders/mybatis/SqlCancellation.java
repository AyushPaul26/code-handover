package sample.orders;

import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Profile("sql")
class SqlCancellation implements CancellationService {
    private final OrderMapper orders;

    SqlCancellation(OrderMapper orders) {
        this.orders = orders;
    }

    @Transactional
    public boolean cancel(long id) {
        return orders.cancelPaid(id) == 1;
    }
}
