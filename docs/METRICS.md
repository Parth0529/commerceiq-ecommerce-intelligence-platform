# Metric definitions and data dictionary

## Data model

The three Parquet files and the matching tables in `commerceiq` contain the entire processed source. The standard reporting window starts on 1 January 2017 and ends on 31 July 2018, inclusive. Sparse transactions before 2017 and the August–October 2018 tail are available for inspection in the facts. The final extract does not support a clean full-year 2018 comparison.

| Relation | Grain and primary key | Rows |
|---|---|---:|
| Orders | One purchase per `order_key` | 99,441 |
| Items | One item per `order_key, line` | 112,650 |
| Payments | One tender entry per `order_key, sequence` | 103,886 |

`order_key` is a positive integer derived from sorted source order identifiers. Buyer, seller and product keys follow the same rule independently. Keys are stable within this source version. A new source version could assign different numbers. The buyer is derived from `customer_unique_id`, since the source `customer_id` identifies the order-specific customer record.

### Orders

| Field | Meaning |
|---|---|
| `order_key`, `buyer_key` | Purchase and buyer identifiers |
| `purchased`, `month` | Original purchase calendar day and YYYY-MM |
| `state`, `region` | Brazilian destination state code and macroregion |
| `status` | Source order state at extraction |
| `promised`, `shipped`, `delivered` | Estimated arrival, carrier handoff and actual customer delivery dates |
| `cycle_days`, `late_days` | Calendar days from purchase to delivery, and delivery minus promise. Positive late days indicate a delay. Missing or invalid dates are excluded from timing measures. |
| `stars` | Last answered review per order, scored 1 through 5. Stable source order breaks timestamp ties. Null when no review is available. |
| `gmv`, `freight` | Sum of line prices and sum of line freight, respectively, in integer centavos |
| `units`, `seller_count` | Number of item rows and distinct sellers in the order |
| `paid`, `payment_count` | Total recorded payment amount in centavos and entry count. A missing child table contributes zero and count zero. |

### Items and payments

| Field | Meaning |
|---|---|
| `line`, `product_key`, `seller_key`, `seller_state` | Order line number, product, merchant and origin state |
| `category` | Product category translated to English when available. Fallbacks use the source label or Unclassified. Selected labels are normalised for readability. |
| `value_cents`, `freight_cents` | Merchandise and shipping charge for a single item, in centavos |
| `sequence`, `method`, `installments` | Tender sequence, type and reported instalment count |
| `amount_cents` | Value of this tender entry in centavos |

## Counting rules

- The period contains **92,580 placed orders**. The default sales filter keeps the **89,860** whose final status is delivered. Purchase month determines attribution even if a package arrives later. A historical monthly result uses eventual outcomes and can differ from a true month-end snapshot.
- Delivered GMV sums delivered item prices. Average basket divides that total by delivered orders. Category rankings use individual item values. Orders in multiple categories count in each affected category. Total GMV still reconciles.
- Payment mix uses recorded payments for delivered orders, including shipping. A voucher and a card on one order count as two tender entries. Reconcile each source independently. The 505 baskets where tender differs from GMV plus shipping remain visible under **Data quality**.
- On-time rate uses 89,852 delivered orders with interpretable dates. Eight have missing timing data. The deadline is inclusive and compared by calendar date. Mean review ignores unrated orders. The low-score rate divides one- and two-star reviews by rated orders in the same timing group.
- Month-over-month and year-over-year rates divide current value by the preceding month or corresponding prior-year month and subtract one. A missing or zero denominator is undefined. Do not sum monthly buyer counts when reporting unique buyers over a longer window.
- The HTML CSV exports preserve money as integer centavos and rates as fractions. Model MAE is in BRL. The interactive app uses BRL and percentage points for fields with `_brl` and `_pct` suffixes. Cohort CSV from Streamlit contains counts.

## Customers and retention

RFM measures recency, frequency and monetary value. Filters run first. The reference date is the day after the last selected month. Recency is the difference in days from the latest delivered purchase. Frequency counts delivered orders, and monetary value sums item prices.

| Frequency | Recency | Value | Segment |
|---|---|---|---|
| At least 2 | ≤90 days | Any | Active repeat |
| At least 2 | >90 days | Any | Lapsed repeat |
| 1 | ≤90 days | ≥75th percentile | Recent high value |
| 1 | >90 days | ≥75th percentile | Lapsed high value |
| 1 | ≤90 days | Below threshold | Recent first order |
| 1 | >90 days | Below threshold | Lapsed first order |

The percentile uses all selected buyers and includes ties. These are descriptive groups. A shorter selection changes the history available for classifying a buyer.

Each cohort begins in the buyer's first observed purchase month within the selection. A buyer with three orders in one month counts once in that cell. M+2 measures the fraction of the original cohort returning exactly two calendar months later. A zero is observed inactivity. A blank is an unobserved month. The repeat-buyer KPI also counts buyers with multiple orders in the same month.

## Forecast protocol

The target is monthly **placed merchandise value** in BRL, including orders later cancelled. The input uses item prices from the final extract. Status is excluded so the model does not use future delivery outcomes. The dataset has no point-in-time revisions. The exercise assumes line prices were known at order time.

1. Start with six months of history and issue one-step predictions each month.
2. Compare the last observation, trailing three-month mean and exponential smoothing with fixed weight 0.6 on the latest actual. Initialise the smoothed level with the first actual.
3. Choose the lowest WAPE across July 2017 through March 2018. Freeze the method before April 2018.
4. Score April–July 2018, updating history only after each observed month. Forecast August from the 19-month history, without using the partial August extract.
5. WAPE equals total absolute error divided by total actual value. MAE is the average absolute error in reais.

Four holdout months are too few for a stable claim about generalisation. This is a historical backtest. It does not estimate current sales.
