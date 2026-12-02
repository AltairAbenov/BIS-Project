-- =========================================================
-- Week 14: the manager adds products from the website (owner: Shointay Aigerim)
-- Which manager added a product and when. NULL = the product came with the
-- shop database (weeks 9-14), not from the website.
-- =========================================================
ALTER TABLE Products ADD COLUMN added_by INTEGER REFERENCES Staff(staff_id) ON DELETE SET NULL;
ALTER TABLE Products ADD COLUMN added_at DATETIME;
