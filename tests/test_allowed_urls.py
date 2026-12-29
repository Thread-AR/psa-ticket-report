import unittest

from shared.allowed_urls import (
    CW_ALLOWED_HOSTS,
    cw_canonical_site_url,
    cw_site_url_problem,
    halo_base_url_problem,
    halo_canonical_base_url,
)


class TestConnectWiseUrls(unittest.TestCase):
    def test_cloud_regions(self):
        self.assertEqual(len(CW_ALLOWED_HOSTS), 4)

    def test_accepts_region_variants(self):
        for host in CW_ALLOWED_HOSTS:
            self.assertIsNone(cw_site_url_problem(f"https://{host}"))
            self.assertEqual(cw_canonical_site_url(host), f"https://{host}")

    def test_rejects_staging(self):
        self.assertIsNotNone(cw_site_url_problem("https://staging.myconnectwise.net"))

    def test_rejects_http(self):
        self.assertIsNotNone(cw_site_url_problem("http://na.myconnectwise.net"))


class TestHaloUrls(unittest.TestCase):
    def test_accepts_subdomain(self):
        url = "https://acme.halopsa.com"
        self.assertIsNone(halo_base_url_problem(url))
        self.assertEqual(halo_canonical_base_url(url), url)

    def test_rejects_path(self):
        self.assertIsNotNone(halo_base_url_problem("https://acme.halopsa.com/extra"))


if __name__ == "__main__":
    unittest.main()