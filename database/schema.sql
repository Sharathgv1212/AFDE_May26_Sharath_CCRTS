-- =====================================================================
-- CCRTS database schema (SQLite-compatible; PostgreSQL-friendly with
-- minor edits noted inline).
--
-- This file documents the schema for evaluators. At runtime the FastAPI
-- backend calls Base.metadata.create_all(...) and seeds demo data via
-- backend/seed.py, so you don't *have* to run this file.
--
-- To rebuild a fresh DB from this script (SQLite):
--    cd database
--    sqlite3 ../backend/ccrts.db < schema.sql
-- =====================================================================

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------
-- USERS  (customers, agents, supervisors, admins)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            VARCHAR(120)  NOT NULL,
    email           VARCHAR(255)  NOT NULL UNIQUE,
    phone           VARCHAR(40),
    password_hash   VARCHAR(255)  NOT NULL,
    role            VARCHAR(20)   NOT NULL DEFAULT 'customer'
                    CHECK (role IN ('customer','agent','supervisor','admin')),
    created_at      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_users_email ON users (email);
CREATE INDEX IF NOT EXISTS ix_users_role  ON users (role);

-- ---------------------------------------------------------------------
-- SESSIONS  (opaque bearer tokens issued on login)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sessions (
    token       VARCHAR(64)  PRIMARY KEY,
    user_id     INTEGER      NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_sessions_user_id ON sessions (user_id);

-- ---------------------------------------------------------------------
-- CATEGORIES
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS categories (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         VARCHAR(80)  NOT NULL UNIQUE,
    description  VARCHAR(255)
);

-- ---------------------------------------------------------------------
-- COMPLAINTS  (the core entity)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS complaints (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_code      VARCHAR(32)  NOT NULL UNIQUE,    -- e.g. CCRTS-000001
    customer_id         INTEGER      NOT NULL REFERENCES users(id),
    assigned_agent_id   INTEGER          REFERENCES users(id),
    category_id         INTEGER      NOT NULL REFERENCES categories(id),
    subject             VARCHAR(200) NOT NULL,
    description         TEXT         NOT NULL,
    priority            VARCHAR(20)  NOT NULL DEFAULT 'medium'
                        CHECK (priority IN ('low','medium','high','critical')),
    status              VARCHAR(30)  NOT NULL DEFAULT 'open'
                        CHECK (status IN ('open','assigned','in_progress',
                                          'pending_customer','escalated',
                                          'resolved','closed')),
    resolution_notes    TEXT,
    sla_due_at          DATETIME     NOT NULL,
    escalated_at        DATETIME,
    resolved_at         DATETIME,
    closed_at           DATETIME,
    created_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_complaints_code            ON complaints (complaint_code);
CREATE INDEX IF NOT EXISTS ix_complaints_customer_id     ON complaints (customer_id);
CREATE INDEX IF NOT EXISTS ix_complaints_assigned_agent  ON complaints (assigned_agent_id);
CREATE INDEX IF NOT EXISTS ix_complaints_category        ON complaints (category_id);
CREATE INDEX IF NOT EXISTS ix_complaints_status          ON complaints (status);
CREATE INDEX IF NOT EXISTS ix_complaints_priority        ON complaints (priority);
CREATE INDEX IF NOT EXISTS ix_complaints_created_at      ON complaints (created_at);

-- ---------------------------------------------------------------------
-- COMPLAINT HISTORY  (audit trail)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS complaint_history (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id    INTEGER NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    actor_id        INTEGER          REFERENCES users(id),
    event           VARCHAR(40)  NOT NULL,
        -- created | status_change | assigned | resolution_added
        -- escalated | reopened | feedback | priority_change
    old_value       VARCHAR(255),
    new_value       VARCHAR(255),
    note            TEXT,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_history_complaint_id ON complaint_history (complaint_id);

-- ---------------------------------------------------------------------
-- ATTACHMENTS
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS attachments (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id    INTEGER      NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    uploader_id     INTEGER      NOT NULL REFERENCES users(id),
    file_name       VARCHAR(255) NOT NULL,
    stored_path     VARCHAR(500) NOT NULL,
    content_type    VARCHAR(120),
    size_bytes      INTEGER      NOT NULL DEFAULT 0,
    created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_attachments_complaint_id ON attachments (complaint_id);

-- ---------------------------------------------------------------------
-- NOTIFICATIONS  (in-app feed; emails additionally land in
-- backend/logs/emails.log for demo purposes.)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS notifications (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER     NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    complaint_id    INTEGER          REFERENCES complaints(id) ON DELETE CASCADE,
    title           VARCHAR(200) NOT NULL,
    message         TEXT         NOT NULL,
    kind            VARCHAR(40)  NOT NULL,
        -- created | assigned | status_change | resolved | escalated | feedback
    is_read         INTEGER      NOT NULL DEFAULT 0,
    created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_notifications_user_id    ON notifications (user_id);
CREATE INDEX IF NOT EXISTS ix_notifications_created_at ON notifications (created_at);

-- ---------------------------------------------------------------------
-- FEEDBACK  (one row per resolved complaint)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS feedback (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id    INTEGER  NOT NULL UNIQUE REFERENCES complaints(id) ON DELETE CASCADE,
    customer_id     INTEGER  NOT NULL REFERENCES users(id),
    rating          INTEGER  NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comments        TEXT,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- =====================================================================
-- SEED DATA
-- Demo users (password for all = 'password123', bcrypt-hashed below).
-- The hash here is a real bcrypt hash for the literal string "password123".
-- =====================================================================

-- bcrypt('password123') with a fixed salt -- valid for sign-in.
-- (If you regenerate, replace this with the output of:
--   python -c "import bcrypt;print(bcrypt.hashpw(b'password123',bcrypt.gensalt()).decode())"
-- )
INSERT OR IGNORE INTO users (id, name, email, phone, password_hash, role) VALUES
  (1, 'Admin User',       'admin@ccrts.example.com',      '+91-9000000001',
      '$2b$12$wF6yEXp3xs60sIc2pPq8MOLrTzfX9XQ6jVbBzCqsXVQVVqFRJsbeS', 'admin'),
  (2, 'Sara Supervisor',  'supervisor@ccrts.example.com', '+91-9000000002',
      '$2b$12$wF6yEXp3xs60sIc2pPq8MOLrTzfX9XQ6jVbBzCqsXVQVVqFRJsbeS', 'supervisor'),
  (3, 'Aman Agent',       'aman.agent@ccrts.example.com', '+91-9000000003',
      '$2b$12$wF6yEXp3xs60sIc2pPq8MOLrTzfX9XQ6jVbBzCqsXVQVVqFRJsbeS', 'agent'),
  (4, 'Priya Agent',      'priya.agent@ccrts.example.com','+91-9000000004',
      '$2b$12$wF6yEXp3xs60sIc2pPq8MOLrTzfX9XQ6jVbBzCqsXVQVVqFRJsbeS', 'agent'),
  (5, 'Rahul Customer',   'rahul@example.com',            '+91-9100000001',
      '$2b$12$wF6yEXp3xs60sIc2pPq8MOLrTzfX9XQ6jVbBzCqsXVQVVqFRJsbeS', 'customer'),
  (6, 'Ananya Customer',  'ananya@example.com',           '+91-9100000002',
      '$2b$12$wF6yEXp3xs60sIc2pPq8MOLrTzfX9XQ6jVbBzCqsXVQVVqFRJsbeS', 'customer'),
  (7, 'Karthik Customer', 'karthik@example.com',          '+91-9100000003',
      '$2b$12$wF6yEXp3xs60sIc2pPq8MOLrTzfX9XQ6jVbBzCqsXVQVVqFRJsbeS', 'customer');

INSERT OR IGNORE INTO categories (id, name, description) VALUES
  (1, 'Billing Issues',              'Invoice errors, double charges, refunds'),
  (2, 'Service Disruption',          'Outages or degraded service'),
  (3, 'Product Defects',             'Damaged or defective products'),
  (4, 'Technical Problems',          'App errors, login problems, etc.'),
  (5, 'Delivery Delays',             'Shipments running late'),
  (6, 'Account Issues',              'Profile, settings, password recovery'),
  (7, 'Customer Service Complaints', 'Agent behaviour, communication issues');

-- A few sample complaints across statuses.  SLA windows below assume
-- the same priority -> hours mapping as the backend (low=72, medium=48,
-- high=24, critical=4).  Created times use SQLite's datetime() helper.
INSERT OR IGNORE INTO complaints
  (id, complaint_code, customer_id, assigned_agent_id, category_id,
   subject, description, priority, status, sla_due_at, created_at, updated_at)
VALUES
  (1, 'CCRTS-000001', 5, 3, 1,
   'Double-charged for monthly plan',
   'I was charged twice for my January subscription.',
   'high', 'assigned',
   datetime('now', '+24 hours'), datetime('now', '-6 hours'), datetime('now', '-6 hours')),

  (2, 'CCRTS-000002', 5, 4, 4,
   'Cannot login from mobile app',
   'Mobile app shows Invalid credentials even with correct password.',
   'medium', 'in_progress',
   datetime('now', '+48 hours'), datetime('now', '-18 hours'), datetime('now', '-18 hours')),

  (3, 'CCRTS-000003', 6, 3, 5,
   'Order #4521 delayed by a week',
   'Promised delivery date passed; no courier update.',
   'medium', 'resolved',
   datetime('now', '+48 hours'), datetime('now', '-30 hours'), datetime('now', '-30 hours')),

  (4, 'CCRTS-000004', 6, 3, 2,
   'Internet outage in our area',
   'No internet since yesterday evening.',
   'critical', 'escalated',
   datetime('now', '+4 hours'), datetime('now', '-8 hours'), datetime('now', '-8 hours')),

  (5, 'CCRTS-000005', 7, NULL, 3,
   'Headphones stopped working in 3 days',
   'Right earbud has no audio.',
   'high', 'open',
   datetime('now', '+24 hours'), datetime('now', '-2 hours'), datetime('now', '-2 hours'));

INSERT OR IGNORE INTO complaint_history (complaint_id, actor_id, event, new_value, note) VALUES
  (1, 5, 'created',       'open',     'Seeded complaint'),
  (1, 3, 'assigned',      '3',        'Assigned to Aman Agent'),
  (1, 3, 'status_change', 'assigned', 'Auto-advanced on assignment'),
  (3, 3, 'resolution_added', NULL,    'Courier rescheduled, package delivered.'),
  (3, 3, 'status_change', 'resolved', 'Customer confirmed receipt');

INSERT OR IGNORE INTO feedback (complaint_id, customer_id, rating, comments) VALUES
  (3, 6, 4, 'Resolution was good, but it took longer than expected.');

-- =====================================================================
-- PHASE 2: ETL & ANALYTICS TABLES
--
-- These tables are populated by the Pandas ETL pipeline in etl/.
-- They live in the same SQLite file as the operational tables but are
-- written via a truncate-and-load pattern: every ETL run wipes them and
-- reinserts from the source dataset (datasets/complaints_dataset.csv).
--
-- At runtime these tables are created by SQLAlchemy's
-- Base.metadata.create_all(...); this DDL is here for documentation /
-- evaluators rebuilding the DB by hand.
-- =====================================================================

-- ---------------------------------------------------------------------
-- ETL_RUNS  (audit log -- one row per pipeline invocation)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS etl_runs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    source          VARCHAR(500) NOT NULL,
    started_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at     DATETIME,
    rows_extracted  INTEGER      NOT NULL DEFAULT 0,
    rows_loaded     INTEGER      NOT NULL DEFAULT 0,
    status          VARCHAR(20)  NOT NULL DEFAULT 'success'
                    CHECK (status IN ('running','success','failed')),
    message         TEXT
);
CREATE INDEX IF NOT EXISTS ix_etl_runs_started_at ON etl_runs (started_at);

-- ---------------------------------------------------------------------
-- ANALYTICS_COMPLAINTS_FACT  (cleaned + enriched complaint rows)
-- One row per complaint after normalization. Drives the per-row breach
-- count + supplies the aggregates below.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics_complaints_fact (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    external_id           VARCHAR(64)  NOT NULL,
    customer_name         VARCHAR(120),
    customer_email        VARCHAR(255),
    category              VARCHAR(80)  NOT NULL,
    priority              VARCHAR(20)  NOT NULL,
    status                VARCHAR(30)  NOT NULL,
    subject               VARCHAR(200),
    channel               VARCHAR(40),
    created_at            DATETIME     NOT NULL,
    resolved_at           DATETIME,
    sla_due_at            DATETIME     NOT NULL,
    sla_hours             FLOAT        NOT NULL,
    resolution_hours      FLOAT,
    resolution_bucket     VARCHAR(20)  NOT NULL,
    assigned_agent_id     INTEGER,
    assigned_agent_name   VARCHAR(120),
    satisfaction_rating   FLOAT,
    sla_breach            BOOLEAN      NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_fact_external_id ON analytics_complaints_fact (external_id);
CREATE INDEX IF NOT EXISTS ix_fact_priority    ON analytics_complaints_fact (priority);
CREATE INDEX IF NOT EXISTS ix_fact_status      ON analytics_complaints_fact (status);
CREATE INDEX IF NOT EXISTS ix_fact_category    ON analytics_complaints_fact (category);
CREATE INDEX IF NOT EXISTS ix_fact_created     ON analytics_complaints_fact (created_at);
CREATE INDEX IF NOT EXISTS ix_fact_bucket      ON analytics_complaints_fact (resolution_bucket);
CREATE INDEX IF NOT EXISTS ix_fact_agent_id    ON analytics_complaints_fact (assigned_agent_id);
CREATE INDEX IF NOT EXISTS ix_fact_breach      ON analytics_complaints_fact (sla_breach);

-- ---------------------------------------------------------------------
-- ANALYTICS_SLA_BREACH_DAILY  (one row per calendar date)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics_sla_breach_daily (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    bucket_date  VARCHAR(10) NOT NULL,        -- YYYY-MM-DD
    total        INTEGER     NOT NULL DEFAULT 0,
    breaches     INTEGER     NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_sla_daily_date ON analytics_sla_breach_daily (bucket_date);

-- ---------------------------------------------------------------------
-- ANALYTICS_CATEGORY_SUMMARY  (one row per category)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics_category_summary (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    category              VARCHAR(80) NOT NULL,
    total                 INTEGER     NOT NULL DEFAULT 0,
    resolved              INTEGER     NOT NULL DEFAULT 0,
    breaches              INTEGER     NOT NULL DEFAULT 0,
    avg_resolution_hours  FLOAT,
    avg_rating            FLOAT
);
CREATE INDEX IF NOT EXISTS ix_cat_summary_category ON analytics_category_summary (category);

-- ---------------------------------------------------------------------
-- ANALYTICS_RESOLUTION_TREND  (one row per month x priority)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics_resolution_trend (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    month                 VARCHAR(7)  NOT NULL,   -- 'YYYY-MM'
    priority              VARCHAR(20) NOT NULL,
    avg_resolution_hours  FLOAT,
    complaints            INTEGER     NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_trend_month    ON analytics_resolution_trend (month);
CREATE INDEX IF NOT EXISTS ix_trend_priority ON analytics_resolution_trend (priority);

-- ---------------------------------------------------------------------
-- ANALYTICS_AGENT_PERFORMANCE  (one row per agent)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics_agent_performance (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id              INTEGER,
    agent_name            VARCHAR(120) NOT NULL,
    assigned              INTEGER      NOT NULL DEFAULT 0,
    resolved              INTEGER      NOT NULL DEFAULT 0,
    breached              INTEGER      NOT NULL DEFAULT 0,
    avg_resolution_hours  FLOAT,
    avg_rating            FLOAT
);
CREATE INDEX IF NOT EXISTS ix_agent_perf_name ON analytics_agent_performance (agent_name);
