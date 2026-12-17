BEGIN;

CREATE TABLE public.expenses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    account_id UUID REFERENCES public.accounts(id) ON DELETE SET NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    category TEXT NOT NULL CHECK (btrim(category) <> ''),
    note TEXT,
    spent_on DATE NOT NULL DEFAULT CURRENT_DATE,
    is_reminder BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX expenses_user_date_idx
    ON public.expenses (user_id, spent_on DESC, created_at DESC, id DESC);

COMMIT;