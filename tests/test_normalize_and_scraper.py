import unittest

from bellhaven.normalize import compare_streets, name_similarity, names_equivalent
from bellhaven.scraper import parse_community, scrape, split_offerings
from tests import mock_server


class StreetTests(unittest.TestCase):
    def test_equivalent_streets(self):
        for a, b in [("3313 Wilmington Pike", "3313 Wilmington Pk"),
                     ("1250 NW Franklin Street", "1250 Northwest Franklin St"),
                     ("4930 W Lake Rd", "4930 West Lake Road"),
                     ("2680 Maple Ave", "2680 Maple Avenue"),
                     ("45 St Lawrence Dr", "45 Saint Lawrence Drive"),
                     ("1420 Harbor Point Dr.", "1420 Harbor Point Drive, Suite 100")]:
            self.assertIn(compare_streets(a, b), ("exact", "fuzzy"), (a, b))

    def test_different_streets(self):
        self.assertEqual(compare_streets("118 Union Square Dr", "240 Market St"), "mismatch")
        self.assertEqual(compare_streets("210 Orchard Lane", "431 Main St"), "mismatch")
        self.assertEqual(compare_streets("", "431 Main St"), "unknown")


class NameTests(unittest.TestCase):
    def test_cosmetic_variants_are_equivalent(self):
        for a, b in [("Bellhaven Rehab and Nursing of Grove City", "Bellhaven Rehabilitation & Nursing of Grove City"),
                     ("Bellhaven of Sycamore Ridge", "Bellhaven at Sycamore Ridge"),
                     ("Arbors at Bellhaven Dayton", "The Arbors at Bellhaven - Dayton"),
                     ("Bellhaven Health Care Center of Ashland", "Bellhaven Healthcare Centre of Ashland")]:
            self.assertTrue(names_equivalent(a, b), (a, b))

    def test_real_renames_are_not_equivalent(self):
        self.assertFalse(names_equivalent("Sunny Acres Retirement Home", "Bellhaven Willow Creek"))
        self.assertFalse(names_equivalent("Bellhaven of New Carlisle", "Bellhaven of Carlisle"))
        self.assertGreater(name_similarity("Bellhaven of New Carlisle", "Bellhaven of Carlisle"), 0.8)


class ParserTests(unittest.TestCase):
    def test_run_together_offerings(self):
        self.assertEqual(split_offerings(["Assisted LivingMemory Support"]), ["Assisted Living", "Memory Support"])
        self.assertEqual(split_offerings(["Short-Term Rehabilitation & Nursing"]), ["Short-Term Rehabilitation & Nursing"])

    def test_label_layout_like_real_site(self):
        html = """<html><head><title>Bellhaven of Maplewood — Bellhaven Senior Living</title></head><body>
        <nav><a href="/">Home</a></nav><h1>Bellhaven of Maplewood</h1>
        <section><h4>Address</h4><div>210 Orchard Lane<br>Maplewood, OH 44280</div>
        <h4>Care Offerings</h4><div><span>Assisted Living</span><span>Memory Support</span></div>
        <h4>Administrator</h4><div>Nadia Duval</div><h4>Phone</h4><div>(614) 250-9447</div></section>
        <a href="/communities">← Back to all communities</a>
        <footer>© 2026 Bellhaven Senior Living. Corporate Office: 400 Bellhaven Way, Columbus, OH</footer></body></html>"""
        loc = parse_community(html, "https://x.test/communities/bellhaven-of-maplewood")
        self.assertEqual((loc.name, loc.street, loc.city, loc.state, loc.zip),
                         ("Bellhaven of Maplewood", "210 Orchard Lane", "Maplewood", "OH", "44280"))
        self.assertEqual(loc.care_offerings, ["Assisted Living", "Memory Support"])
        self.assertEqual((loc.administrator, loc.phone), ("Nadia Duval", "(614) 250-9447"))
        self.assertEqual(loc.warnings, [])

    def test_inline_labels_and_jsonld(self):
        html = """<h1>Amberly Manor</h1><p>Address: 4390 Darrow Rd, Hudson, OH 44236</p>
        <p>Care Offerings: Assisted Living</p><p>Phone: (330) 228-4392</p>"""
        loc = parse_community(html, "https://x.test/communities/amberly-manor")
        self.assertEqual((loc.street, loc.city, loc.state, loc.zip), ("4390 Darrow Rd", "Hudson", "OH", "44236"))
        jsonld = """<script type="application/ld+json">{"@type":"LocalBusiness","name":"Bellhaven of Tiffin",
        "address":{"streetAddress":"45 St Lawrence Dr","addressLocality":"Tiffin","addressRegion":"OH","postalCode":"44883"}}
        </script><h1>Bellhaven of Tiffin</h1><dl><dt>Care Offerings</dt><dd>Short-Term Rehabilitation &amp; Nursing</dd></dl>"""
        loc = parse_community(jsonld, "https://x.test/communities/bellhaven-of-tiffin")
        self.assertEqual((loc.street, loc.city, loc.zip), ("45 St Lawrence Dr", "Tiffin", "44883"))
        self.assertEqual(loc.care_offerings, ["Short-Term Rehabilitation & Nursing"])


class CrawlTests(unittest.TestCase):
    def test_finds_community_linked_only_from_homepage(self):
        server, _w, base = mock_server.start("A")
        try:
            result = scrape(base)
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(len(result.locations), 35)
        self.assertEqual(result.outside_directory, ["bellhaven-meadows-of-findlay"])
        self.assertEqual(sorted({c["count"] for c in result.count_claims}), [34, 35])
        self.assertEqual(result.warnings, [])
        erie = next(l for l in result.locations if l.slug == "bellhaven-shores-of-erie")
        self.assertEqual(erie.care_offerings, ["Assisted Living", "Memory Support"])


if __name__ == "__main__":
    unittest.main()
