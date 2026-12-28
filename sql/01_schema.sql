-- Ownership boundary: these three tables are exclusively for the Olist snapshot.
CREATE SCHEMA IF NOT EXISTS commerceiq;
CREATE TABLE IF NOT EXISTS commerceiq.orders (
    order_key integer PRIMARY KEY, buyer_key integer NOT NULL,
    purchased date NOT NULL, month text NOT NULL, state text NOT NULL, region text NOT NULL,
    status text NOT NULL, promised date, shipped date, delivered date,
    cycle_days integer CHECK (cycle_days >= 0), late_days integer,
    stars smallint CHECK (stars BETWEEN 1 AND 5),
    gmv bigint NOT NULL CHECK (gmv>=0), freight bigint NOT NULL CHECK (freight>=0),
    units integer NOT NULL, seller_count integer NOT NULL,
    paid bigint NOT NULL CHECK (paid>=0), payment_count integer NOT NULL,
    CHECK (month = to_char(purchased,'YYYY-MM'))
);
CREATE TABLE IF NOT EXISTS commerceiq.items (
    order_key integer REFERENCES commerceiq.orders, line integer NOT NULL,
    product_key integer NOT NULL, seller_key integer NOT NULL,
    seller_state text NOT NULL, category text NOT NULL,
    value_cents bigint NOT NULL CHECK(value_cents>=0),
    freight_cents bigint NOT NULL CHECK(freight_cents>=0),
    PRIMARY KEY(order_key,line)
);
CREATE TABLE IF NOT EXISTS commerceiq.payments (
    order_key integer REFERENCES commerceiq.orders, sequence integer NOT NULL,
    method text NOT NULL, installments integer NOT NULL CHECK(installments>=0),
    amount_cents bigint NOT NULL CHECK(amount_cents>=0),
    PRIMARY KEY(order_key,sequence)
);
CREATE INDEX IF NOT EXISTS iq_buyer ON commerceiq.orders(buyer_key,purchased);
CREATE INDEX IF NOT EXISTS iq_region ON commerceiq.orders(region,state,month) WHERE status='delivered';
CREATE INDEX IF NOT EXISTS iq_category ON commerceiq.items(category,order_key);
