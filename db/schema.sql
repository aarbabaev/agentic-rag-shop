CREATE TABLE shoppers (
    id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL
) STRICT;

CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    shopper_id TEXT NOT NULL REFERENCES shoppers(id),
    product TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN (
        'electronics', 'apparel', 'home', 'personal_care', 'digital', 'grocery'
    )),
    image TEXT NOT NULL,
    placed_on TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('delivered', 'in_transit', 'payment_failed')),
    delivered_on TEXT,
    estimated_delivery_on TEXT,
    total_minor INTEGER NOT NULL CHECK (total_minor >= 0),
    currency TEXT NOT NULL CHECK (currency = 'AED'),
    UNIQUE (id, shopper_id),
    CHECK (
        (status = 'delivered' AND delivered_on IS NOT NULL AND estimated_delivery_on IS NULL)
        OR (status = 'in_transit' AND delivered_on IS NULL AND estimated_delivery_on IS NOT NULL)
        OR (status = 'payment_failed' AND delivered_on IS NULL AND estimated_delivery_on IS NULL)
    )
) STRICT;

CREATE INDEX orders_shopper_placed ON orders (shopper_id, placed_on DESC, id DESC);

CREATE TABLE payment_transactions (
    order_id TEXT NOT NULL,
    shopper_id TEXT NOT NULL,
    attempt INTEGER NOT NULL CHECK (attempt > 0),
    status TEXT NOT NULL CHECK (status IN ('paid', 'failed')),
    attempted_on TEXT NOT NULL,
    total_minor INTEGER NOT NULL CHECK (total_minor >= 0),
    currency TEXT NOT NULL CHECK (currency = 'AED'),
    failure_reason TEXT,
    PRIMARY KEY (order_id, shopper_id, attempt),
    FOREIGN KEY (order_id, shopper_id) REFERENCES orders(id, shopper_id),
    CHECK ((status = 'failed') = (failure_reason IS NOT NULL))
) STRICT;
