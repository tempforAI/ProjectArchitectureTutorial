package com.example.shop.adapter.in.web;

import com.example.shop.application.port.in.PlaceOrderUseCase;
import com.example.shop.application.port.in.ShopQueries;
import com.example.shop.domain.DomainException;
import com.example.shop.domain.Order;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

/**
 * 入站适配器：把 HTTP 请求翻译成对入站端口的调用，再把结果和业务异常翻译回 HTTP。
 * 它只依赖入站端口（接口），不知道后面是哪个实现、用的什么数据库。
 */
@RestController
class OrderController {
    record ItemDto(long productId, int quantity) {}

    record PlaceOrderRequest(String userId, List<ItemDto> items) {}

    private final PlaceOrderUseCase placeOrder;
    private final ShopQueries queries;

    OrderController(PlaceOrderUseCase placeOrder, ShopQueries queries) {
        this.placeOrder = placeOrder;
        this.queries = queries;
    }

    @GetMapping("/products")
    List<ShopQueries.ProductStock> products() {
        return queries.listProducts();
    }

    @PostMapping("/orders")
    Order create(@RequestBody PlaceOrderRequest req) {
        List<PlaceOrderUseCase.Item> items = req.items() == null ? List.of() : req.items().stream()
                .map(i -> new PlaceOrderUseCase.Item(i.productId(), i.quantity())).toList();
        return placeOrder.placeOrder(req.userId(), items);
    }

    @GetMapping("/orders/{id}")
    Order get(@PathVariable long id) {
        return queries.getOrder(id);
    }

    @ExceptionHandler(DomainException.class)
    ResponseEntity<Map<String, String>> onError(DomainException e) {
        HttpStatus status = switch (e.kind()) {
            case NOT_FOUND -> HttpStatus.NOT_FOUND;
            case CONFLICT -> HttpStatus.CONFLICT;
            case INVALID -> HttpStatus.BAD_REQUEST;
        };
        return ResponseEntity.status(status).body(Map.of("error", e.getMessage()));
    }
}
