-- ============================================================
-- JinerAutoBot — Supabase Database Init Script
-- Run this in: Supabase Dashboard → SQL Editor
-- ============================================================

-- Users table
CREATE TABLE IF NOT EXISTS public.users (
    telegram_id  BIGINT PRIMARY KEY,
    username     TEXT,
    first_name   TEXT,
    credits      INTEGER      NOT NULL DEFAULT 10,
    is_banned    BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- Transactions table
CREATE TABLE IF NOT EXISTS public.transactions (
    id           UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    telegram_id  BIGINT       NOT NULL REFERENCES public.users(telegram_id),
    type         TEXT         NOT NULL CHECK (type IN ('free_trial', 'topup', 'spend', 'refund', 'admin_grant')),
    amount       INTEGER      NOT NULL,
    description  TEXT,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- Jobs table
CREATE TABLE IF NOT EXISTS public.jobs (
    id                      UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    telegram_id             BIGINT       NOT NULL REFERENCES public.users(telegram_id),
    provider                TEXT         NOT NULL,           -- 'comfyui' | 'gemini' | 'veo3'
    command                 TEXT         NOT NULL,           -- 'gen' | 'genapi' | 'edit' | 'video'
    status                  TEXT         NOT NULL DEFAULT 'queued'
                                         CHECK (status IN ('queued', 'processing', 'completed', 'failed')),
    input_prompt            TEXT,
    input_image_file_id     TEXT,                           -- Telegram file_id if user sent image
    style_preset            TEXT,
    output_image_file_ids   TEXT[],                         -- Array of Telegram file_ids after sending
    credits_cost            INTEGER      NOT NULL DEFAULT 1,
    error_message           TEXT,
    processing_time_ms      INTEGER,
    created_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    completed_at            TIMESTAMPTZ
);

-- NOTE: This bot uses the service_role key (set SUPABASE_KEY in .env).
-- RLS is intentionally left enabled; the service_role key bypasses it server-side.
-- Never use the anon key for this bot — it will be blocked by RLS on INSERT/UPDATE.

-- Indexes
CREATE INDEX IF NOT EXISTS idx_jobs_telegram_id        ON public.jobs(telegram_id);
CREATE INDEX IF NOT EXISTS idx_jobs_status             ON public.jobs(status);
CREATE INDEX IF NOT EXISTS idx_transactions_telegram_id ON public.transactions(telegram_id);

-- Auto-update updated_at on users
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_users_updated_at ON public.users;
CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON public.users
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
