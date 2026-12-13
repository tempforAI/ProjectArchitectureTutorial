package com.example.rdbmsdemo;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

/** 几个 JDBC 小工具，让演示代码读起来和 Python 版一样短 */
final class Jdbc {
    private Jdbc() {
    }

    /** 执行查询，返回所有行，每行是一个 List */
    static List<List<Object>> query(Connection conn, String sql, Object... params) throws SQLException {
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            for (int i = 0; i < params.length; i++) {
                ps.setObject(i + 1, params[i]);
            }
            try (ResultSet rs = ps.executeQuery()) {
                int cols = rs.getMetaData().getColumnCount();
                List<List<Object>> rows = new ArrayList<>();
                while (rs.next()) {
                    List<Object> row = new ArrayList<>(cols);
                    for (int c = 1; c <= cols; c++) {
                        row.add(rs.getObject(c));
                    }
                    rows.add(row);
                }
                return rows;
            }
        }
    }

    /** 执行增删改或 DDL，返回影响的行数 */
    static int update(Connection conn, String sql, Object... params) throws SQLException {
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            for (int i = 0; i < params.length; i++) {
                ps.setObject(i + 1, params[i]);
            }
            ps.execute();
            return Math.max(ps.getUpdateCount(), 0);
        }
    }

    /** 查一个数字，比如 COUNT(*) */
    static long scalar(Connection conn, String sql, Object... params) throws SQLException {
        return ((Number) query(conn, sql, params).get(0).get(0)).longValue();
    }

    static int stockOf(Connection conn) throws SQLException {
        return (int) scalar(conn, "SELECT stock FROM product WHERE id = 1");
    }

    static void resetStock(Connection conn) throws SQLException {
        update(conn, "UPDATE product SET stock = 100, version = 0 WHERE id = 1");
    }
}
