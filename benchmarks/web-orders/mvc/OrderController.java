package sample.orders;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final CancellationService service;

    OrderController(CancellationService service) {
        this.service = service;
    }

    @PostMapping("/{id}/cancel")
    ResponseEntity<Void> cancel(@PathVariable("id") long id) {
        if (service.cancel(id)) return ResponseEntity.noContent().build();
        return ResponseEntity.status(409).build();
    }

    @GetMapping("/{id}/cancel")
    String explain(@PathVariable("id") long id) {
        return "취소 가능 여부는 제출 시점에 확인합니다.";
    }
}
