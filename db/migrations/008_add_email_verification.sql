BEGIN;

ALTER TABLE public.users
    ADD COLUMN email_verified_at TIMESTAMPTZ,
    ADD COLUMN verification_token_hash TEXT,
    ADD COLUMN verification_requested_at TIMESTAMPTZ,
    ADD CONSTRAINT users_verification_token_pair CHECK (
        (verification_token_hash IS NULL) = (verification_requested_at IS NULL)
    );

CREATE UNIQUE INDEX users_verification_token_idx
    ON public.users (verification_token_hash)
    WHERE verification_token_hash IS NOT NULL;

COMMIT;
