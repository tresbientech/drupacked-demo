"""WordPal converts a WordPress theme on a fresh demo, and the site serves it across a restart.

The conversion runs on the demo's Bundled Node. It downloads the theme from wordpress.org
and WordPress Playground from npm.
"""

import re
import socket
import unittest

import harness
import node_cases

ADMIN_USER = "wordpal-admin"
ADMIN_PASSWORD = "Wordpal.conversion.test.2026"
THEME = "twentytwentyfour"

# No product deadline: the first conversion downloads Playground, WordPress and the theme.
CONVERT_SECONDS = 900

STYLESHEET = re.compile(r'<link rel="stylesheet"[^>]*href="([^"]+)"')
# The conversion exits 0 when some Templates fail, and lists each one under "Left out:".
LEFT_OUT_TEMPLATE = re.compile(r"^\S+ Template: .*$", re.MULTILINE)
# WordPress renders index for no route of this theme. The other four are custom
# Templates that an editor assigns to one post or page, and Canvas stores no tree on a node.
LEFT_OUT = [
    "index Template: no route converts it.",
    "single-with-sidebar Template: no route converts it.",
    "page-no-title Template: Canvas stores no component tree on a node (Canvas issue 3498525).",
    "page-wide Template: Canvas stores no component tree on a node (Canvas issue 3498525).",
    "page-with-sidebar Template: Canvas stores no component tree on a node (Canvas issue 3498525).",
]


class WordPalConversion(harness.ConformanceCase):
    PLATFORMS = (harness.LINUX, harness.MACOS, harness.WINDOWS)
    WRITABLE = True

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if node_cases.musl():
            raise unittest.SkipTest(node_cases.MUSL_SKIP)
        try:
            socket.create_connection(("wordpress.org", 443), timeout=10).close()
        except OSError:
            raise unittest.SkipTest("wordpress.org is unreachable")

    def setUp(self):
        super().setUp()
        self.data = self.case_dir / "data"
        self.site = harness.Site(harness.BINARY, self.case_dir / "site")

    def tearDown(self):
        self.site.stop()

    def serves_the_theme(self):
        status, _, page = self.site.fetch("/")
        self.assertEqual(200, status)
        stylesheets = [href for href in STYLESHEET.findall(page)
                       if f"/themes/custom/{THEME}/" in href or f"theme={THEME}" in href]
        self.assertTrue(stylesheets, f"/ links no stylesheet of the {THEME} theme")
        status, _, _ = self.site.fetch(stylesheets[0].replace("&amp;", "&"))
        self.assertEqual(200, status)

    def test_a_converted_theme_serves_across_a_restart(self):
        self.site.start(self.data, "--admin-user", ADMIN_USER, "--admin-password", ADMIN_PASSWORD)
        self.site.stop()

        converted = harness.run([str(harness.BINARY), "drush", "--data-dir", str(self.data),
                                 "wpc", THEME, "--target=canvas"],
                                cwd=self.case_dir, capture_output=True, text=True, timeout=CONVERT_SECONDS)
        output = converted.stdout + converted.stderr
        self.assertEqual(converted.returncode, 0, output)
        self.assertEqual(LEFT_OUT, LEFT_OUT_TEMPLATE.findall(output))

        self.site.start(self.data)
        self.serves_the_theme()
        self.site.stop()
        self.site.start(self.data)
        self.serves_the_theme()
