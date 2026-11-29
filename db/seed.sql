INSERT INTO shoppers (id, display_name) VALUES
    ('demo-shopper', 'Alex Morgan'),
    ('other-shopper-alex', 'Alex Rivera'),
    ('other-shopper-mira', 'Mira Brooks');

INSERT INTO orders (
    id, shopper_id, product, category, image, placed_on, status, delivered_on,
    estimated_delivery_on, total_minor, currency
) VALUES
    ('NS-1049', 'demo-shopper', 'Travel backpack', 'apparel', '/images/backpack.svg',
        date($today, '-2 days'), 'in_transit', NULL, date($today, '+1 day'), 28900, 'AED'),
    ('NS-1048', 'demo-shopper', 'USB-C charging station', 'electronics', '/images/charger.svg',
        date($today, '-3 days'), 'payment_failed', NULL, NULL, 17900, 'AED'),
    ('NS-1047', 'demo-shopper', 'Wireless earbuds', 'electronics', '/images/earbuds.svg',
        date($today, '-8 days'), 'delivered', date($today, '-6 days'), NULL, 34900, 'AED'),
    ('NS-1046', 'demo-shopper', 'Compact mechanical keyboard', 'electronics', '/images/keyboard.svg',
        date($today, '-12 days'), 'delivered', date($today, '-10 days'), NULL, 27900, 'AED'),
    ('NS-1045', 'demo-shopper', 'Insulated water bottle', 'home', '/images/bottle.svg',
        date($today, '-19 days'), 'delivered', date($today, '-17 days'), NULL, 7900, 'AED'),
    ('NS-1044', 'demo-shopper', 'Adjustable desk lamp', 'home', '/images/lamp.svg',
        date($today, '-26 days'), 'delivered', date($today, '-23 days'), NULL, 14500, 'AED'),
    ('NS-1043', 'demo-shopper', 'Running shoes', 'apparel', '/images/shoes.svg',
        date($today, '-32 days'), 'delivered', date($today, '-30 days'), NULL, 32900, 'AED'),
    ('NS-1042', 'demo-shopper', 'Cotton crewneck hoodie', 'apparel', '/images/hoodie.svg',
        date($today, '-45 days'), 'delivered', date($today, '-42 days'), NULL, 15900, 'AED'),
    ('NS-1041', 'demo-shopper', 'Pour-over coffee kit', 'home', '/images/coffee.svg',
        date($today, '-55 days'), 'delivered', date($today, '-52 days'), NULL, 12900, 'AED'),
    ('NS-1040', 'demo-shopper', 'Bluetooth tracker', 'electronics', '/images/tracker.svg',
        date($today, '-63 days'), 'delivered', date($today, '-61 days'), NULL, 9900, 'AED'),
    ('NS-1039', 'demo-shopper', 'Digital productivity course', 'digital', '/images/course.svg',
        date($today, '-68 days'), 'delivered', date($today, '-68 days'), NULL, 5900, 'AED'),
    ('NS-1038', 'demo-shopper', 'Assorted snack box', 'grocery', '/images/snacks.svg',
        date($today, '-75 days'), 'delivered', date($today, '-73 days'), NULL, 8900, 'AED'),
    ('NS-2042', 'other-shopper-alex', 'Midnight telescope', 'electronics', '/images/tracker.svg',
        date($today, '-1 day'), 'payment_failed', NULL, NULL, 209900, 'AED'),
    ('NS-2041', 'other-shopper-alex', 'Travel backpack', 'apparel', '/images/backpack.svg',
        date($today, '-4 days'), 'delivered', date($today, '-1 day'), NULL, 37900, 'AED'),
    ('NS-2040', 'other-shopper-alex', 'Reading floor lamp', 'home', '/images/lamp.svg',
        date($today, '-12 days'), 'delivered', date($today, '-9 days'), NULL, 20500, 'AED'),
    ('NS-3042', 'other-shopper-mira', 'Wireless earbuds', 'electronics', '/images/earbuds.svg',
        date($today, '-1 day'), 'in_transit', NULL, date($today, '+4 days'), 29900, 'AED'),
    ('NS-3041', 'other-shopper-mira', 'Studio headphones', 'electronics', '/images/earbuds.svg',
        date($today, '-3 days'), 'delivered', date($today, '-1 day'), NULL, 24900, 'AED');

INSERT INTO payment_transactions (
    order_id, shopper_id, attempt, status, attempted_on, total_minor, currency, failure_reason
)
SELECT id, shopper_id, 1,
    CASE WHEN status = 'payment_failed' THEN 'failed' ELSE 'paid' END,
    placed_on, total_minor, currency,
    CASE id
        WHEN 'NS-1048' THEN 'Card declined by your bank'
        WHEN 'NS-2042' THEN 'Synthetic issuer challenge'
    END
FROM orders;
