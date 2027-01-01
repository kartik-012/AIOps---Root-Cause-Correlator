DO $check$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM writer_guard.authority
                 WHERE singleton AND epoch=0 AND NOT promoted AND generation IS NULL)
     OR EXISTS (SELECT 1 FROM public.services) THEN
    RAISE EXCEPTION 'Expected an uninitialized standby';
  END IF;
  BEGIN
    INSERT INTO public.services SELECT * FROM public.services WHERE false;
    RAISE EXCEPTION 'Inactive writer failed to reject a statement';
  EXCEPTION WHEN SQLSTATE '25006' THEN
    IF SQLERRM <> 'Inactive writer' THEN RAISE; END IF;
  END;
END
$check$;
SELECT 'blocked' AS inactive_writer,
  (SELECT count(*) FROM public.services) AS services,
  (SELECT count(*) FROM pg_trigger WHERE tgname='require_writer' AND tgenabled='O') AS active_guards,
  (SELECT count(*) FROM pg_policies WHERE schemaname IN ('public','writer_guard')
    AND policyname IN ('internal_only','writer_metadata')) AS policies,
  (SELECT count(*) FROM pg_class c CROSS JOIN pg_roles r
   WHERE c.relnamespace IN ('public'::regnamespace,'writer_guard'::regnamespace)
   AND c.relkind='r' AND r.rolname IN ('anon','authenticated','service_role')
   AND has_table_privilege(r.oid,c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES')) AS api_grants,
  epoch, promoted FROM writer_guard.authority;
