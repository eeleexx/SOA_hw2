-- V3: Promo codes table
CREATE TYPE discount_type AS ENUM ('PERCENTAGE', 'FIXED_AMOUNT');

CREATE TABLE promo_codes (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code             VARCHAR(20)     NOT NULL UNIQUE,
    discount_type    discount_type   NOT NULL,
    discount_value   DECIMAL(12, 2)  NOT NULL,
    min_order_amount DECIMAL(12, 2)  NOT NULL DEFAULT 0,
    max_uses         INTEGER         NOT NULL,
    current_uses     INTEGER         NOT NULL DEFAULT 0,
    valid_from       TIMESTAMP       NOT NULL,
    valid_until      TIMESTAMP       NOT NULL,
    active           BOOLEAN         NOT NULL DEFAULT TRUE
);

CREATE INDEX idx_promo_codes_code ON promo_codes (code);
