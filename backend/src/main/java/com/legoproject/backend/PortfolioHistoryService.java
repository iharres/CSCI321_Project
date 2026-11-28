package com.legoproject.backend;

import org.springframework.stereotype.Service;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.NavigableMap;
import java.util.HashMap;
import java.util.Locale;

@Service
public class PortfolioHistoryService {

    private final LegoSetRepository legoSetRepository;
    private final PriceHistoryService priceHistoryService;

    public PortfolioHistoryService(
            LegoSetRepository legoSetRepository,
            PriceHistoryService priceHistoryService) {

        this.legoSetRepository = legoSetRepository;
        this.priceHistoryService = priceHistoryService;
    }

    public InvestmentHistoryResponse getInvestmentHistory(Long userId, String period) throws Exception {
        List<LegoSet> sets = legoSetRepository.findByUserId(userId);
        int undated = (int) sets.stream().filter(s -> s.getPurchaseDate() == null).count();
        if (undated > 0) {
            List<InvestmentHistoryResponse.Point> points = getPortfolioHistory(userId, period).stream()
                    .map(p -> new InvestmentHistoryResponse.Point(p.getDate(), p.getValue(), null))
                    .toList();
            return new InvestmentHistoryResponse(points, undated, false);
        }
        if (sets.isEmpty()) return new InvestmentHistoryResponse(List.of(), 0, true);
        LocalDate today = LocalDate.now();
        LocalDate start = today.minusMonths(switch (period.toUpperCase(Locale.ROOT)) {
            case "1M" -> 1; case "3M" -> 3; case "12M" -> 12; default -> 6;
        });
        Map<String, NavigableMap<LocalDate, Double>> prices = new HashMap<>();
        for (LegoSet set : sets) {
            String key = priceKey(set);
            if (prices.containsKey(key)) continue;
            NavigableMap<LocalDate, Double> observations = new TreeMap<>();
            for (PriceHistoryPoint point : priceHistoryService.getPriceHistory(set.getSetNumber(), set.getCondition(), period)) {
                LocalDate observed = point.getDate().plusDays(6);
                if (!observed.isAfter(today) && Double.isFinite(point.getValue()) && point.getValue() > 0) {
                    observations.put(observed, point.getValue());
                }
            }
            prices.put(key, observations);
        }
        return new InvestmentHistoryResponse(buildInvestmentPoints(sets, prices, start, today), 0, true);
    }

    static String priceKey(LegoSet set) {
        return set.getSetNumber() + ":" + (set.getCondition() == null ? "NEW" : set.getCondition());
    }

    static List<InvestmentHistoryResponse.Point> buildInvestmentPoints(
            List<LegoSet> sets, Map<String, NavigableMap<LocalDate, Double>> prices,
            LocalDate start, LocalDate today) {
        List<InvestmentHistoryResponse.Point> points = new ArrayList<>();
        for (LocalDate day = start; !day.isAfter(today); day = day.plusDays(1)) {
            double cost = 0, market = 0;
            boolean complete = true;
            for (LegoSet set : sets) {
                if (set.getPurchaseDate() == null || day.isBefore(set.getPurchaseDate())) continue;
                cost += set.getPurchasePrice();
                Double value = null;
                if (day.equals(today)) {
                    value = set.getCurrentValue();
                } else {
                    NavigableMap<LocalDate, Double> series = prices.get(priceKey(set));
                    Map.Entry<LocalDate, Double> observation = series == null ? null : series.floorEntry(day);
                    if (observation != null) value = observation.getValue();
                }
                if (value == null || !Double.isFinite(value) || value <= 0) complete = false;
                else market += value;
            }
            points.add(new InvestmentHistoryResponse.Point(day,
                    complete ? round(market) : null, round(cost)));
        }
        return points;
    }

    private static double round(double n) { return Math.round(n * 100.0) / 100.0; }

    public List<PortfolioHistoryPoint> getPortfolioHistory(
            Long userId,
            String period) throws Exception {

        List<LegoSet> sets =
                legoSetRepository.findByUserId(userId);

        if (sets.isEmpty()) {
            return new ArrayList<>();
        }

        Map<LocalDate, Double> portfolioValues =
                new TreeMap<>();

        Map<LocalDate, Integer> holdingCounts =
                new TreeMap<>();

        for (LegoSet set : sets) {

            List<PriceHistoryPoint> history =
                    priceHistoryService.getPriceHistory(
                            set.getSetNumber(),
                            set.getCondition(),
                            period
                    );

            if (history == null || history.isEmpty()) {
                return new ArrayList<>();
            }

            for (PriceHistoryPoint point : history) {

                portfolioValues.merge(
                        point.getDate(),
                        point.getValue(),
                        Double::sum
                );

                holdingCounts.merge(
                        point.getDate(),
                        1,
                        Integer::sum
                );
            }
        }

        List<PortfolioHistoryPoint> portfolioHistory =
                new ArrayList<>();

        for (Map.Entry<LocalDate, Double> entry :
                portfolioValues.entrySet()) {

            LocalDate date = entry.getKey();

            /*
             * Only include dates where every holding
             * has a known market value.
             */
            if (holdingCounts.getOrDefault(date, 0)
                    == sets.size()) {

                double value =
                        Math.round(entry.getValue() * 100.0)
                                / 100.0;

                portfolioHistory.add(
                        new PortfolioHistoryPoint(
                                date,
                                value
                        )
                );
            }
        }

        return portfolioHistory;
    }
}