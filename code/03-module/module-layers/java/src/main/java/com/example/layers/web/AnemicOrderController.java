package com.example.layers.web;

import com.example.layers.anemic.AnemicOrderService;
import com.example.layers.web.dto.OrderResponse;
import com.example.layers.web.dto.PlaceOrderRequest;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/** 贫血写法的入口。DTO 和异常处理和充血版共用，只有中间那一段换了，方便对比。 */
@RestController
@RequestMapping("/api/anemic/orders")
public class AnemicOrderController {
    private final AnemicOrderService service;

    public AnemicOrderController(AnemicOrderService service) {
        this.service = service;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public OrderResponse place(@Valid @RequestBody PlaceOrderRequest request) {
        return service.placeOrder(request);
    }
}
