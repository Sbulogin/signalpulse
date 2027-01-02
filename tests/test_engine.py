import unittest
from engine import classify_track

class TrackClassificationTests(unittest.TestCase):
    def test_account_executive_is_not_misclassified_as_design(self):
        self.assertEqual(classify_track("Account Executive, Commercial - Private Equity"), "Operations")

    def test_product_designer_is_design(self):
        self.assertEqual(classify_track("Senior Product Designer"), "Design & Creative")

    def test_product_manager_is_product(self):
        self.assertEqual(classify_track("Senior Product Manager"), "Product")

    def test_software_engineer_is_engineering(self):
        self.assertEqual(classify_track("Senior Software Engineer"), "Engineering & AI")

    def test_marketing_manager_is_product(self):
        self.assertEqual(classify_track("Marketing Manager"), "Product")

if __name__ == "__main__":
    unittest.main()
