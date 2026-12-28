# Where should operations invest next?

**Recommendation** · Revisit delivery capacity in São Paulo and Rio de Janeiro before increasing acquisition spend. Test customer follow-up separately so its impact can be measured.

## 1. Growth came from more baskets

| January–July | 2017 | 2018 | Change |
|---|---:|---:|---:|
| Delivered GMV | R$2,438,756.43 | R$6,379,548.48 | +161.59% |
| Delivered orders | 17,805 | 46,432 | +160.78% |
| Mean basket | R$136.97 | R$137.40 | +0.31% |
| On-time share | 96.37% | 92.06% | −4.30 percentage points |

The comparison uses the same seven months in both years and computes changes before rounding. Order growth implies more packages to handle. Average basket size moved by less than one real.

**Next analysis** · Split purchase-to-delivery time at carrier handoff. Compare median and 90th percentile dispatch and transit days for similar seller and destination pairs. Exclude missing handoffs and report their frequency.

## 2. Separate high volume from poor reliability

São Paulo had 1,532 late orders across 37,235 measured deliveries. Rio de Janeiro had nearly as many late orders (1,453) across 11,587 measured deliveries. Together they account for about 49% of the 6,138 delays.

Among reviewed orders, 63.69% of late deliveries received one or two stars. The corresponding rate was 9.38% for on-time deliveries. Product mix, customer expectations and seller quality could contribute to that gap.

**Pilot** · Pick comparable shipping routes in Rio de Janeiro, randomise eligible dispatch batches to earlier handoff or existing practice and compare late rates. Monitor freight per parcel, cancellations and damage reports. Do not extend promised dates solely to improve the on-time metric.

## 3. Measure repeat purchasing

Of 86,960 observed buyers, 2,609 placed at least two delivered orders. The 15,924 high-spend one-time buyers who had been inactive for over 90 days form a possible win-back audience.

**Pilot** · With a consenting audience in a real first-party system, compare follow-up messaging to a random holdout. Predefine a 60-day repeat-order rate and monitor unsubscribe rates. These anonymised records cannot be used to contact buyers. Revenue uplift and margin impact have not been measured.

## 4. Keep the simple benchmark

| Method | Validation WAPE | Holdout WAPE | Holdout MAE |
|---|---:|---:|---:|
| Previous month | 18.78% | **4.67%** | R$43,835.17 |
| Three-month mean | **16.42%** | 8.27% | R$77,567.33 |
| Exponential smoothing | 16.64% | 6.04% | R$56,705.65 |

The selected three-month mean produced a historical August 2018 estimate of R$919,049.74 in placed merchandise. The simpler baseline did better on holdout. Keep both in future rolling evaluations and collect additional full seasonal cycles before committing inventory.

## Three-minute walkthrough

1. **Overview** · Switch from January–July 2017 to January–July 2018. Explain the difference between growth in order count and basket value.
2. **Delivery** · Select Southeast and compare SP and RJ. Explain why raw late counts and late rates answer different questions.
3. **Customers** · Return to Brazil and Full period. Explain the difference between an observed zero and a future cohort cell.
4. **Forecast** · Describe why the selected method lost on holdout. Show the same headline numbers in the Excel brief.
5. **Technical follow-up** · Open `sql/02_views.sql`. Explain why grouping each child table before the join prevents duplicate sales.

Source · [Olist, Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), adapted under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
