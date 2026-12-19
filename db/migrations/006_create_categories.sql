BEGIN;

CREATE TABLE public.categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL CHECK (btrim(name) <> ''),
    user_id UUID REFERENCES public.users (id) ON DELETE CASCADE,
    is_default BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (is_default = (user_id IS NULL))
);

CREATE UNIQUE INDEX categories_custom_name_key
    ON public.categories (user_id, lower(name)) WHERE NOT is_default;

CREATE UNIQUE INDEX categories_default_name_key
    ON public.categories (lower(name)) WHERE is_default;

INSERT INTO public.categories (name, is_default) VALUES
    ('Food & Dining', true),
    ('Travel & Transport', true),
    ('Shopping', true),
    ('Bills & Utilities', true),
    ('Entertainment', true),
    ('Other', true);

COMMIT;
