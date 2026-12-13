package com.example.layered.domain;

import java.util.List;

public record Order(long id, String userId, List<OrderLine> lines, int amount, int discount, int total,
                    String status) {}
