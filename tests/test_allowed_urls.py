import unittest

from shared.allowed_urls import (
    CW_ALLOWED_HOSTS,
    CW_CUSTOM_SITE_WARNING,
    cw_canonical_site_url,
    cw_is_standard_cloud_url,
    cw_site_url_format_problem,
    halo_base_url_problem,
    halo_canonical_base_url,
    warn_if_non_standard_connectwise_site,
)


class TestConnectWiseUrls(unittest.TestCase):
    def test_cloud_regions(self):
        self.assertEqual(len(CW_ALLOWED_HOSTS), 4)

    def test_accepts_region_variants(self):
        for host in CW_ALLOWED_HOSTS:
            self.assertIsNone(cw_site_url_format_problem(f"https://{host}"))
            self.assertEqual(cw_canonical_site_url(f"https://{host}"), f"https://{host}")
            self.assertTrue(cw_is_standard_cloud_url(f"https://{host}"))

    def test_accepts_self_hosted_https(self):
        url = "https://connectwise.corp.local"
        self.assertIsNone(cw_site_url_format_problem(url))
        self.assertEqual(cw_canonical_site_url(url), url)
        self.assertFalse(cw_is_standard_cloud_url(url))

    def test_accepts_custom_port(self):
        url = "https://cw.internal:8443"
        self.assertEqual(cw_canonical_site_url(url), url)

    def test_non_cloud_not_format_error(self):
        self.assertIsNone(cw_site_url_format_problem("https://staging.myconnectwise.net"))

    def test_rejects_http(self):
        self.assertIsNotNone(cw_site_url_format_problem("http://na.myconnectwise.net"))

    def test_warning_constant_present(self):
        self.assertIn("self-hosted", CW_CUSTOM_SITE_WARNING.lower())

    def test_warn_helper_quiet(self):
        import io
        import sys

        buf = io.StringIO()
        old = sys.stdout
        sys.stdout = buf
        try:
            warn_if_non_standard_connectwise_site("https://cw.local", quiet=True)
            self.assertEqual(buf.getvalue(), "")
            warn_if_non_standard_connectwise_site("https://na.myconnectwise.net", quiet=False)
            self.assertEqual(buf.getvalue(), "")
            warn_if_non_standard_connectwise_site("https://cw.local", quiet=False)
            self.assertIn("self-hosted", buf.getvalue().lower())
        finally:
            sys.stdout = old


class TestHaloUrls(unittest.TestCase):
    def test_accepts_subdomain(self):
        url = "https://acme.halopsa.com"
        self.assertIsNone(halo_base_url_problem(url))
        self.assertEqual(halo_canonical_base_url(url), url)

    def test_rejects_path(self):
        self.assertIsNotNone(halo_base_url_problem("https://acme.halopsa.com/extra"))


if __name__ == "__main__":
    unittest.main()