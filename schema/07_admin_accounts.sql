-- =========================================================
-- Week 14: the admin resets passwords and deletes staff accounts (owner: Bakyt Aiganym)
--
-- Staff.must_change_password = 1: the admin gave a temporary password, so the person
--   must choose their own password right after logging in.
-- Staff.deleted_at: an account with history (deliveries) cannot be removed from the
--   database (FOREIGN KEY ... RESTRICT), so it is anonymised and switched off instead.
-- Admin_Actions: who did what with which account and when (the admin is also checked).
-- =========================================================
ALTER TABLE Staff ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0 CHECK (must_change_password IN (0, 1));
ALTER TABLE Staff ADD COLUMN deleted_at DATETIME;

CREATE TABLE Admin_Actions (
    action_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    admin_id   INTEGER NOT NULL,
    staff_id   INTEGER NOT NULL,          -- not a FOREIGN KEY: the row stays after the account is deleted
    staff_name VARCHAR(100) NOT NULL,     -- the name at the moment of the action
    action     VARCHAR(20) NOT NULL CHECK (action IN ('reset_password', 'delete', 'anonymise', 'disable', 'enable')),
    done_at    DATETIME NOT NULL,
    FOREIGN KEY (admin_id) REFERENCES Staff(staff_id) ON DELETE RESTRICT
);
