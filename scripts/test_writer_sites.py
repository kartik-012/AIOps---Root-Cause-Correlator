"""Regression checks for the read-only deployment gate. No network required."""
from types import SimpleNamespace
from unittest import TestCase, main

from check_writer_sites import check_locations, check_transport


class TransportTest(TestCase):
    def connection(self, host="db.example", protocol="TLSv1.3", server_tls=True, writable=True):
        info = SimpleNamespace(host=host, ssl_in_use=bool(protocol), ssl_attribute=lambda _: protocol)
        return SimpleNamespace(
            connection=SimpleNamespace(driver_connection=SimpleNamespace(info=info)),
            exec_driver_sql=lambda _: SimpleNamespace(one=lambda: (writable, server_tls)),
        )

    def test_direct_and_managed(self):
        check_transport(self.connection())
        check_transport(self.connection("test.neon.tech", server_tls=False))

    def test_denied(self):
        for conn in (
            self.connection("test.neon.tech", protocol=None),
            self.connection("test.neon.tech", writable=False),
            self.connection("test.neon.tech.example", server_tls=False),
            self.connection("db.supabase.co", server_tls=False),
            self.connection(protocol="TLSv1.1"),
        ):
            with self.assertRaises(RuntimeError):
                check_transport(conn)

    def test_provider_reuse(self):
        for hosts in (["a.neon.tech", "b.neon.tech", "c.example"],
                      ["a.supabase.co", "b.example", "C.SUPABASE.CO."]):
            with self.assertRaises(ValueError):
                check_locations(["a", "b", "c"], hosts)


if __name__ == "__main__":
    main()
