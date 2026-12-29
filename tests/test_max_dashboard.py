from html.parser import HTMLParser
from pathlib import Path
import runpy
import unittest


RENDER = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_dashboard.py"))["render"]


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def report():
    return {
        "id": "horizon_infinity_max",
        "candidate": "0.1.0-experimental.119.8.24",
        "expected": 119,
        "matched": 93,
        "public_ready": False,
        "index_sha256": "f" * 64,
        "editions": [
            dict(id="horizon_infinity", name="Outlands", version="0.1.0-rc.4", count=49),
            dict(id="horizon_infinity_plus", name="Plus", version=None, count=None),
            dict(id="horizon_infinity_max", name="Max", version="0.1.0-rc.1", count=56),
        ],
        "files": [
            dict(id="jade_horizon", name="Jade", kind="mod", required="0.1.4", current="0.1.5",
                 reason=None, signing_key_registered=False),
            dict(id="jei_hzn", name="JEI", kind="native-mod", required="0.10.16", current="0.10.12",
                 reason="version", signing_key_registered=True),
            dict(id="unknown", name=None, kind="mod", required="1", current=None,
                 reason="unlisted", signing_key_registered=False),
        ],
    }


class MaxDashboardTests(unittest.TestCase):
    def test_distinguishes_public_max_from_private_candidate(self):
        data = report()
        html = RENDER(data)
        self.assertEqual(data, report())
        self.assertIn("Max 119 is a private catalog test", html)
        self.assertIn("56</span>Public Max client packages", html)
        self.assertIn("0.1.0-rc.1", html)
        self.assertIn("93 of 119</span>Exact public pins", html)
        self.assertIn("26</span>Missing exact public pins", html)
        self.assertIn("Exact public release pending · 0.10.16", html)
        self.assertIn("Exact public match · 0.1.4", html)
        self.assertIn('href="index.html"', html)
        self.assertIn("No public release", html)

    def test_rows_and_controls_support_filtering_without_hiding_initial_data(self):
        html = RENDER(report())
        page = Page(html)
        statuses = [(row["data-state"], row["data-other"]) for tag, row in page.tags
                    if tag == "tr" and "data-state" in row]
        self.assertEqual(statuses, [("matched", "1"), ("missing", "1"), ("missing", "0")])
        self.assertIn(("label", {"for": "query"}), page.tags)
        self.assertIn(("label", {"for": "filter"}), page.tags)
        self.assertIn(("p", {"id": "results", "role": "status"}), page.tags)
        self.assertEqual([attrs["value"] for tag, attrs in page.tags if tag == "option"],
                         ["all", "matched", "missing", "other"])
        self.assertIn("Registered owner key", html)
        self.assertNotIn("<script src=", html)
        self.assertNotIn("<img", html)

    def test_escape_metadata_and_omit_private_report_fields(self):
        data = report()
        data["files"][0]["name"] = '<img src=x onerror="alert(1)">'
        data["files"][1]["reason"] = "<svg onload=alert(1)>"
        data["index_sha256"] = "file:///private/path"
        data["gaps"] = {"private-cache-directory": "secret-data"}
        html = RENDER(data)
        self.assertIn("&lt;img src=x onerror=&quot;alert(1)&quot;&gt;", html)
        self.assertNotIn("<img", html)
        self.assertNotIn("<svg", html)
        self.assertNotIn("private/path", html)
        self.assertNotIn("private-cache-directory", html)
        self.assertNotIn("secret-data", html)

    def test_public_ready_message(self):
        data = report()
        data["matched"] = 119
        data["public_ready"] = True
        data["editions"][-1].update(version=data["candidate"], count=119)
        html = RENDER(data)
        self.assertIn("Max 119 is available in Modpacks", html)
        self.assertNotIn("private catalog test", html)
