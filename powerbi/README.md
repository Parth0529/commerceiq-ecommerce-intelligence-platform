# CommerceIQ for Power BI

## Open the project

Keep `CommerceIQ.pbip`, `CommerceIQ.Report` and `CommerceIQ.SemanticModel` next to one another. Use a current Windows Power BI Desktop build that supports the Power BI project format and enhanced report definitions (PBIR). Enable project support in Preview features if required by your build.

Open `CommerceIQ.pbip` and choose **Refresh** to evaluate the embedded Power Query data. The project ships without Desktop's local data cache. Both pages use the `Sales` table. The M query contains a compressed copy of the 507 observed month, region and state combinations. There are no network or file-path dependencies for the model.

| Page | Questions |
|---|---|
| Sales overview | How much merchandise was delivered? Which state led by GMV? What was the average basket? |
| Delivery and reviews | Which states had the most delays? What share arrived on time? How many orders were reviewed? |

Each page has four cards, a region slicer, a monthly trend, a state chart and a detailed table. Sort trends by `Month` ascending if needed. All month keys are ISO year-month strings.

### Checks after refresh

- Reset the region slicer. Expect R$12,342,450.49 delivered GMV, 89,860 orders, 6,138 late orders and 93.17% on time.
- The monthly and state numbers should equal the matching [Excel](../reports/CommerceIQ.xlsx) totals. The percentage measures divide summed components so small states receive the right weight.
- The model intentionally omits unique buyer counts. Summing state-month buyer counts would double-count shoppers. Use the Python and PostgreSQL views for that analysis.

### CSV and DAX fallback

If your Desktop version cannot open the source project, import [Sales.csv](Sales.csv) as a table named `Sales`. Set Month, Region and State to text and all other fields to whole numbers. Disable automatic date conversion on Month. [Measures.dax](Measures.dax) contains a DAX query with twelve measure definitions and a monthly query. Use the right-hand expressions as model measures, or run the whole file in DAX query view for a temporary check. Format ratios as percentages and BRL values as currency.

After opening and refreshing in Desktop you can save a local PBIX copy. The package contains editable PBIP source. JSON schema and data checks were run in Linux. Desktop rendering is unverified.

Regenerating via `python -m commerceiq.powerbi` overwrites the supplied project definitions. Preserve a separate copy of Desktop edits first.

[Microsoft project documentation](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview) · [Dataset attribution](../ATTRIBUTION.md)
