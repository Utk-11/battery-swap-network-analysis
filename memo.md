# Memo: where the network loses swaps, and what to fix first

**Scope:** 24-station battery-swap network, Delhi NCR, Jul–Sep 2026 (synthetic data)
**Sources:** SQL queries in `sql/`, Excel dashboard in `excel/`, what-if from `generate_data.py --what-if`

## Summary

The network lost **13,482 of 221,210 swap requests (6.1%)** to stock-outs in the quarter, worth **Rs 14.7 lakh** of revenue. Overall capacity is not the problem, because every zone ran at 48–62% of capacity in September. The problem is **where the batteries sit and when they are needed**. Moving 30 batteries between stations, at no capital cost, cut stock-outs by **29%** in a re-simulation of the quarter.

## Findings

1. **Two stations cause half the problem.** The transit hubs S17 (Noida) and S21 (Gurugram) run at 87% utilisation and lose about 1 swap in 5. Together they account for **49% of all stock-outs**, and the five worst stations account for 77%.
2. **The evening peak drives it.** **61% of stock-outs happen between 17:00 and 21:00.** The morning rush from 08:00 to 10:00 adds another 18%.
3. **Meanwhile, batteries sit idle.** Five residential and industrial stations run below 40% utilisation while holding 138 batteries.
4. **Stock-outs drive drivers away.** Of July sign-ups with no stock-out in their first 14 days, **84%** were still using the network 60 days later. Of those with 2 or more, only **46%** were.
5. **The falling stock-out rate hides a loss.** The monthly rate fell from 9.6% to 3.8%, partly because the drivers who kept hitting stock-outs left.
6. **Every station covers its running costs, but the newest are near breakeven.** In September, S19, S20 and S23 served 37–45 swaps a day against a breakeven of 31–32.

## Recommendations

1. **Rebalance now.** Move 6 batteries from each of S03, S07, S11, S12 and S15 to S17, S21, S18, S22 and S01. In the what-if run, stock-outs fell from 13,482 to 9,596 (−29%), revenue rose by Rs 17.3 lakh in the quarter (+7.6%), and 158 more drivers were still active at quarter end (+8%).
2. **Charge for the evening.** At S17 and S21, schedule charging so every battery is full by 17:00. If stock-outs stay above 5% there, add 4–6 batteries at each.
3. **Protect new drivers.** Track "stock-outs in a driver's first 14 days" as a KPI, and point new drivers to nearby stations with spare batteries.
4. **Be careful with new residential sites.** They run close to breakeven. The next sites should be near the busy Noida and Gurugram transit hubs.

## Next steps

- Pilot the rebalance at two stations for two weeks. Track the stock-out rate, average wait and 14-day retention against two similar stations that are left unchanged.
- Replace the assumed prices, costs and the 2-hour charge time with real figures, then re-run the queries.

## Caveats

- The data is synthetic.
- The model uses one battery type for both vehicle types.
- The 2-hour charge time is fixed.
- Battery health and the cost of moving batteries are not modelled.
- The what-if is a simulation, and its gains include drivers who stay because they no longer hit stock-outs.
