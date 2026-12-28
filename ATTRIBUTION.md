# Data attribution

**Olist** · [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) · Kaggle version 2.

The source dataset is provided under [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-nc-sa/4.0/). The adapted data in this project, including processed facts and data extracts in reports, is shared under that same licence. Credit Olist, retain the source and licence links, identify modifications and share adapted data under the same terms for noncommercial use. There is no endorsement or affiliation with Olist.

## Changes made in CommerceIQ

- Selected eight CSV files. Excluded geolocation coordinates, review text and original identifier strings.
- Replaced identifiers with integer keys, mapped states to macroregions, standardised category and payment names, normalised dates and converted BRL amounts to integer centavos.
- Aggregated item and tender values per order, resolved multiple reviews to a single latest response, and derived delivery durations and delay measures.
- Produced Parquet tables, aggregate HTML views, a Power BI model and CSV, an Excel workbook and analytical summaries using a defined historical window.

See [source-lock.json](source-lock.json) for the original file checksums and [data/manifest.json](data/manifest.json) for the snapshot checksums. The original Kaggle archive is omitted.

The data licence describes the source and adapted data. Software dependencies retain their own terms. This notice does not grant a separate open-source licence for the application code.
