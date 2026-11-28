package com.legoproject.backend;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class InvestmentHistoryTest {
    @Test void purchasesIncreaseCostOnExactDates() {
        LocalDate start=LocalDate.of(2026,1,1);
        LegoSet a=new LegoSet("10294","Titanic",500,600);
        a.setPurchaseDate(start.plusDays(1));
        LegoSet b=new LegoSet("10281","Bonsai",50,60);
        b.setPurchaseDate(start.plusDays(3));
        var points=PortfolioHistoryService.buildInvestmentPoints(List.of(a,b),Map.of(),start,start.plusDays(4));
        assertEquals(0.0,points.get(0).investedCapital().doubleValue());
        assertEquals(500.0,points.get(1).investedCapital().doubleValue());
        assertEquals(500.0,points.get(2).investedCapital().doubleValue());
        assertEquals(550.0,points.get(3).investedCapital().doubleValue());
        assertEquals(660.0,points.get(4).value().doubleValue());
    }
    @Test void missingPriceRemainsUnknown() {
        LocalDate start=LocalDate.of(2026,1,1);
        LegoSet a=new LegoSet("10294","Titanic",500,600);
        a.setPurchaseDate(start);
        var points=PortfolioHistoryService.buildInvestmentPoints(List.of(a),Map.of(),start,start.plusDays(1));
        assertNull(points.get(0).value());
        assertEquals(500.0,points.get(0).investedCapital().doubleValue());
    }
}
