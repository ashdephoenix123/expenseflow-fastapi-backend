BEGIN;

ALTER TABLE public.users
    ADD COLUMN reset_token_hash TEXT,
    ADD COLUMN reset_requested_at TIMESTAMPTZ,
    ADD CONSTRAINT users_reset_token_pair CHECK (
        (reset_token_hash IS NULL) = (reset_requested_at IS NULL)
    );

CREATE UNIQUE INDEX users_reset_token_idx ON public.users (reset_token_hash)
    WHERE reset_token_hash IS NOT NULL;

COMMIT;
