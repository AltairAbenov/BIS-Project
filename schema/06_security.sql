-- =========================================================
-- Week 14: password hashing and overall security (owner: Khassanov Ramazan)
--
-- Login_Attempts: every log in attempt (right or wrong).
--   5 wrong passwords for one email in 15 minutes -> this email is locked for 15 minutes,
--   so nobody can guess a password by trying thousands of them.
--   Only the email, the IP address and the time are stored - never the typed password.
-- App_Settings: values of this installation, e.g. the secret key of the session cookie.
--   The key is made randomly on the first start and stays in the local shop.db,
--   so it is never written in the code or in GitHub.
-- =========================================================
CREATE TABLE Login_Attempts (
    attempt_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    email        VARCHAR(100) NOT NULL,
    ip           VARCHAR(45)  NOT NULL,
    success      INTEGER      NOT NULL CHECK (success IN (0, 1)),
    attempted_at DATETIME     NOT NULL
);
CREATE INDEX login_attempts_email_time ON Login_Attempts (email, attempted_at);

CREATE TABLE App_Settings (
    name  VARCHAR(50) PRIMARY KEY,
    value VARCHAR(200) NOT NULL
);
