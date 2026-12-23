"""Unit tests for conservative 8GB title skip and reserved price-refresh slots."""
from __future__ import annotations

import unittest

import tracker


class DetailSlotAllocationTests(unittest.TestCase):
    def test_title_explicitly_low_ram_matches_clear_low_ram_titles(self):
        self.assertTrue(tracker._title_explicitly_low_ram("Portátil Lenovo IdeaPad 15 Ryzen 5 8GB 512GB"))
        self.assertTrue(tracker._title_explicitly_low_ram("Portátil HP 15 8GB/512GB"))
        self.assertTrue(tracker._title_explicitly_low_ram("ASUS Vivobook 4GB DDR4 256GB"))

    def test_title_explicitly_low_ram_never_confuses_vram_or_high_ram(self):
        self.assertFalse(tracker._title_explicitly_low_ram("Portátil Gaming Lenovo LOQ RTX 5060 8GB 16GB DDR5"))
        self.assertFalse(tracker._title_explicitly_low_ram("Portátil ASUS TUF RTX 4060 8GB GDDR6"))
        self.assertFalse(tracker._title_explicitly_low_ram("Portátil HP OMEN 32GB 1TB RTX 5070 8GB"))
        self.assertFalse(tracker._title_explicitly_low_ram("Portátil Gaming ASUS TUF RTX 5050 8GB"))
        self.assertFalse(tracker._title_explicitly_low_ram("Portátil Lenovo IdeaPad Slim 3 15.6\" 512GB SSD"))

    def test_allocate_detail_slots_reserves_quota_for_price_refreshes(self):
        used = {"n": 0}
        cap = 10

        def reserve():
            if used["n"] >= cap:
                return False
            used["n"] += 1
            return True

        uncached_new = [{"loja": "A", "url": f"https://a/{i}"} for i in range(12)]
        price_candidates = [
            (10.0 - i, {"loja": "UPTECHBOX", "url": f"https://up/{i}"}, {}, {})
            for i in range(5)
        ]
        to_fetch, price_fetch, identity_fetch = tracker._allocate_detail_slots(
            uncached_new,
            price_candidates,
            [],
            max_price_refreshes=5,
            max_identity_refreshes=2,
            reserved_price_slots=4,
            remaining_slots_fn=lambda: cap - used["n"],
            reserve_slot_fn=reserve,
            balance_price_fn=tracker._select_balanced_price_refreshes,
        )
        self.assertEqual(used["n"], 10)
        self.assertEqual(len(price_fetch), 4)
        self.assertEqual(len(to_fetch), 6)
        self.assertEqual(len(identity_fetch), 0)

    def test_allocate_detail_slots_uses_all_slots_for_new_when_no_price_refreshes(self):
        used = {"n": 0}
        cap = 10

        def reserve():
            if used["n"] >= cap:
                return False
            used["n"] += 1
            return True

        uncached_new = [{"loja": "A", "url": f"https://a/{i}"} for i in range(12)]
        to_fetch, price_fetch, identity_fetch = tracker._allocate_detail_slots(
            uncached_new,
            [],
            [],
            max_price_refreshes=5,
            max_identity_refreshes=2,
            reserved_price_slots=4,
            remaining_slots_fn=lambda: cap - used["n"],
            reserve_slot_fn=reserve,
            balance_price_fn=tracker._select_balanced_price_refreshes,
        )
        self.assertEqual(used["n"], 10)
        self.assertEqual(len(price_fetch), 0)
        self.assertEqual(len(to_fetch), 10)
        self.assertEqual(len(identity_fetch), 0)


if __name__ == "__main__":
    unittest.main()
