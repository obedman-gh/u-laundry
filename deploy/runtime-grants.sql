-- Run in the migrated ULaundry database as its owner. Provision ulaundry_app
-- separately as a dedicated LOGIN role without schema ownership or extra roles.
BEGIN;
GRANT USAGE ON SCHEMA public TO ulaundry_app;
GRANT SELECT ON public.schema_migrations TO ulaundry_app;
GRANT SELECT, INSERT, UPDATE ON
    public.staff, public.staff_sessions, public.customers, public.services,
    public.orders, public.order_tracking_tokens, public.cash_shifts
TO ulaundry_app;
GRANT SELECT, INSERT ON
    public.order_items, public.service_revisions, public.order_status_events,
    public.order_command_receipts, public.payments, public.refunds,
    public.ledger_entries, public.shift_cash_movements, public.audit_events,
    public.auth_events
TO ulaundry_app;
GRANT USAGE ON SEQUENCE public.auth_events_id_seq TO ulaundry_app;
COMMIT;
