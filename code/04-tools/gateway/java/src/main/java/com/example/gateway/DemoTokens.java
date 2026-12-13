package com.example.gateway;

import java.util.Map;

/**
 * 演示用的「token → 用户」对照表。
 *
 * 真实项目里，token 一般是登录服务签发的 JWT（一段带签名的字符串），
 * 网关用公钥验签、检查过期时间，然后从里面取出用户 id，不需要查数据库。
 * 这里为了让你一眼看懂流程，直接写死两个 token。Python 版用的是同一张表。
 */
final class DemoTokens {
    static final Map<String, String> TOKEN_TO_USER = Map.of(
            "token-alice", "1001",
            "token-bob", "1002"
    );

    private DemoTokens() {
    }
}
