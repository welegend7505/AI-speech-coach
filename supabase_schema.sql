-- Phase 11 - Supabase schema for AI Speech Practice Coach.
-- Paste into Supabase SQL Editor and Run (safe to re-run: if not exists).

-- One row per /analyze run (the CONTEXT.md response contract, flattened).
create table if not exists public.sessions (
    id              uuid primary key default gen_random_uuid(),
    user_id         text not null,
    transcript      text not null,
    wpm             int  not null,
    filler_count    int  not null,
    filler_breakdown jsonb not null default '{}'::jsonb,   -- {"um": 3, "like": 2}
    grammar_issues  jsonb not null default '[]'::jsonb,    -- [{message, position}]
    confidence_score int not null,                          -- 0-100
    pitch_variance  real not null,
    pause_count     int  not null,
    ai_feedback     text not null,
    created_at      timestamptz not null default now()
);

-- One row per pronunciation practice attempt (Phase 7/7B). Mastery state is
-- derivable: consecutive correct for a (user, word) = trailing streak of
-- is_correct ordered by created_at.
create table if not exists public.pronunciation_attempts (
    id                 uuid primary key default gen_random_uuid(),
    user_id            text not null,
    word               text not null,
    is_correct         boolean not null,
    attempt_audio_url  text,                                -- optional
    created_at         timestamptz not null default now()
);

-- History/dashboard queries filter by user and order by time.
create index if not exists sessions_user_created_idx
    on public.sessions (user_id, created_at desc);
create index if not exists pronunciation_user_word_created_idx
    on public.pronunciation_attempts (user_id, word, created_at desc);

-- Row Level Security: the backend uses the service_role key (bypasses RLS),
-- the frontend's anon key can only touch rows belonging to the signed-in
-- user once Supabase Auth lands (Phase 12/13). Without a policy, anon access
-- is fully blocked - which is the safe default.
alter table public.sessions enable row level security;
alter table public.pronunciation_attempts enable row level security;

create policy "own sessions" on public.sessions
    for all to authenticated using (user_id = auth.uid()::text)
    with check (user_id = auth.uid()::text);

create policy "own pronunciation attempts" on public.pronunciation_attempts
    for all to authenticated using (user_id = auth.uid()::text)
    with check (user_id = auth.uid()::text);
