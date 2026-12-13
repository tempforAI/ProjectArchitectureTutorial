package com.example.layers.web;

import com.example.layers.application.OrderApplicationService;
import com.example.layers.application.PlaceOrderCommand;
import com.example.layers.web.dto.OrderResponse;
import com.example.layers.web.dto.PlaceOrderRequest;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Controller 只做三件事：
 *   1. @Valid 触发 DTO 的格式校验
 *   2. 把 DTO 翻译成应用层的命令
 *   3. 把领域对象翻译成响应 DTO
 * 没有 if 判断业务，没有 SQL，没有 @Transactional。
 */
@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderApplicationService service;

    public OrderController(OrderApplicationService service) {
        this.service = service;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public OrderResponse place(@Valid @RequestBody PlaceOrderRequest request) {
        var command = new PlaceOrderCommand(request.items().stream()
                .map(i -> new PlaceOrderCommand.Item(i.sku(), i.quantity()))
                .toList());
        return OrderResponse.from(service.placeOrder(command));
    }

    @GetMapping("/{id}")
    public OrderResponse get(@PathVariable long id) {
        return OrderResponse.from(service.getOrder(id));
    }
}
