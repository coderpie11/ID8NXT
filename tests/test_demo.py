import unittest

from demo import render


class DemoTests(unittest.TestCase):
    def test_custom_counts_and_escaping(self):
        page = render("Pickup is free.", "Pickup is free. Pickup is not free. <script>alert(1)</script>")
        self.assertIn("<b>1</b> Supported", page)
        self.assertIn("<b>1</b> Contradicted", page)
        self.assertIn("<b>0</b> Unsupported", page)
        self.assertIn("<b>1</b> Off Topic", page)
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)

    def test_empty_answer(self):
        self.assertIn("Enter an answer to check.", render("Pickup is free.", ""))
