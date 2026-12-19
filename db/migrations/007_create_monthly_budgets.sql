BEGIN;

CREATE TABLE public.monthly_budgets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users (id) ON DELETE CASCADE,
    month_key TEXT NOT NULL CHECK (
        month_key ~ '^[0-9]{4}-(0[1-9]|1[0-2])$' AND month_key >= '0001-01'
    ),
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, month_key)
);

COMMIT;
