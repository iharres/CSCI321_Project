package com.legoproject.backend;

import java.time.LocalDate;
import java.util.List;

/** History of current holdings, not a lifetime transaction ledger. */
public record InvestmentHistoryResponse(List<Point> points, int undatedHoldings, boolean dated) {
    public record Point(LocalDate date, Double value, Double investedCapital) {}
}
