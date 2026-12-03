import unittest

from uploader.sign import canonical_string, sign


class SignTest(unittest.TestCase):
    def test_signature_is_64_hex_characters(self):
        value = sign("k", "post", "/v1/parcels", {"a": "1"}, 1, b"{}")
        self.assertRegex(value, r"^[0-9a-f]{64}$")

    def test_same_input_same_signature(self):
        first = sign("k", "POST", "/v1/parcels", {"a": "1"}, 1, b"{}")
        second = sign("k", "POST", "/v1/parcels", {"a": "1"}, 1, b"{}")
        self.assertEqual(first, second)

    def test_method_is_upper_cased(self):
        text = canonical_string("post", "/v1/parcels", {"a": "1"}, 1, b"{}")
        self.assertTrue(text.startswith("POST\n"))


if __name__ == "__main__":
    unittest.main()
