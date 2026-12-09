package sample.orders;

import jakarta.persistence.*;

@Entity
@Table(name = "orders")
class Order {
    @Id
    private Long id;

    @Column(name = "status")
    private String status;

    boolean cancelPaid() {
        if (!"PAID".equals(status)) return false;
        status = "CANCELED";
        return true;
    }
}
