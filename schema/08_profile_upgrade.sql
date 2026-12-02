-- =========================================================
-- Week 14: profile upgrade (owner: Yeleussizova Zhannur)
-- A profile photo for staff and customers. The file is saved in
-- shop/static/img/avatars/ with a random name; the table keeps only the file name.
-- NULL = no photo, the first letters of the name are shown instead.
-- =========================================================
ALTER TABLE Staff ADD COLUMN avatar VARCHAR(100);
ALTER TABLE Customers ADD COLUMN avatar VARCHAR(100);
