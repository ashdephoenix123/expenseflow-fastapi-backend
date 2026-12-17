BEGIN;

CREATE TABLE public.accounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users (id) ON DELETE CASCADE,
    name TEXT NOT NULL CHECK (btrim(name) <> ''),
    is_primary BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT accounts_user_name_key UNIQUE (user_id, name)
);

CREATE UNIQUE INDEX accounts_one_primary_per_user
    ON public.accounts (user_id)
    WHERE is_primary;

COMMIT;