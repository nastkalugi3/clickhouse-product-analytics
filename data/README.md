# Data

`make data` downloads `events.parquet` (17 MB, 885,129 rows) here and checks its SHA-256.
The file is not stored in git.

- **Origin:** "eCommerce events history in electronics store", collected by the
  [REES46 Open CDP](https://rees46.com/) project and published by Michael Kechinov on
  [Kaggle](https://www.kaggle.com/datasets/mkechinov/ecommerce-events-history-in-electronics-store).
- **Copy used here:** the Parquet version on
  [Hugging Face](https://huggingface.co/datasets/everyinfra/ecommerce-electronics-user-events-dataset),
  because it downloads without an account. That page states CC BY 4.0. The mirror was not made by
  the original authors, so check the original terms before any use beyond study.

| Column | Meaning |
|---|---|
| `event_time` | Time of the event, UTC |
| `event_type` | `view`, `cart` or `purchase` |
| `product_id`, `category_id` | Identifiers |
| `category_code` | Category path such as `computers.components.videocards`; empty for 27% of rows |
| `brand` | Brand; empty for 24% of rows |
| `price` | Item price; the currency is not stated |
| `user_id`, `user_session` | Anonymous identifiers; the session is empty in 165 rows |
