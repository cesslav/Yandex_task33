"""

Тесты нормализации. 
Запуск из корня: python normalize/test_normalize.py

Кейсы я взял из реальных строк data/raw_services.jsonl и из раздела
«Что важно знать роли 2» в collect/README.md.

"""
import unittest

from text_norm import load_dictionaries, normalize_name

D = load_dictionaries()


def norm(name, sec=("Прайс",)):
    return normalize_name(name, list(sec), D)


class TestCleaning(unittest.TestCase):
    def test_lower_and_spaces(self):
        self.assertEqual(norm("  Замена   Масла ")["name_norm"], "замена масла")

    def test_yo(self):
        self.assertEqual(norm("Замена щёток стеклоочистителя")["name_norm"],
                         "замена щеток стеклоочистителя")

    def test_typos(self):
        self.assertEqual(norm("замена шруза")["name_norm"], "замена шруса")
        self.assertEqual(norm("замена радитора")["name_norm"], "замена радиатора")
        self.assertEqual(norm("замена сайленблока")["name_norm"], "замена сайлентблока")
        self.assertEqual(norm("Замена ШРУСа наружнего")["name_norm"], "замена шруса наружного")


class TestWordOrder(unittest.TestCase):
    def test_object_first(self):
        self.assertEqual(norm("Моторное масло (с фильтром) — замена")["name_norm"],
                         "замена моторного масла с фильтром")

    def test_qty_tail(self):
        self.assertEqual(norm("Диск тормозной – замена(1шт.)")["name_norm"],
                         "замена тормозного диска 1 шт")

    def test_matches_direct_order(self):
        self.assertEqual(norm("Диск тормозной – замена(1шт.)")["name_norm"],
                         norm("Замена тормозного диска (1шт.)")["name_norm"])


class TestAbbreviations(unittest.TestCase):
    def test_su(self):
        self.assertEqual(norm("С/у защиты ДВС")["name_norm"], "снятие установка защиты двигателя")

    def test_cap_repair(self):
        r = norm("Кап.ремонт двигателя ДВС")
        self.assertEqual(r["name_norm"], "капитальный ремонт двигателя")
        self.assertEqual(r["norm_status"], "ok")

    def test_short_brake_pads(self):
        self.assertEqual(norm("Замена торм. колодок перед")["name_norm"],
                         "замена передних тормозных колодок")

    def test_unknown_abbrev_flagged(self):
        self.assertEqual(norm("Замена подш. ступицы")["norm_status"], "needs_review")


class TestSectionContext(unittest.TestCase):
    def test_air_filter(self):
        self.assertEqual(norm("Воздушный", ["Замена фильтров"])["name_norm"],
                         "замена воздушного фильтра")

    def test_diagnostics(self):
        self.assertEqual(norm("Диагностика", ["Тормозная система"])["name_norm"],
                         "диагностика тормозной системы")

    def test_r10(self):
        self.assertEqual(norm("R10", ["Шиноремонт"])["name_norm"], "шиноремонт r10")

    def test_unknown_fragment_flagged(self):
        r = norm("Непонятный", ["Замена фильтров"])
        self.assertEqual(r["norm_status"], "needs_review")
        self.assertIn("context_generic", r["norm_rules"])


class TestMeaningPreserved(unittest.TestCase):
    def test_bez_not_dropped(self):
        r = norm("Замена свечей зажигания без снятия коллектора 4шт")
        self.assertIn("без снятия коллектора", r["name_norm"])
        self.assertIn("без снятия коллектора", r["norm_features"]["composition"])
        self.assertIn("4 шт", r["norm_features"]["quantity"])

    def test_promyvka_differs(self):
        a = norm("Жидкость охлаждающая — замена")["name_norm"]
        b = norm("Жидкость охлаждающая — замена с промывкой системы")["name_norm"]
        self.assertNotEqual(a, b)

    def test_stoyka_composition(self):
        r = norm("Задний амортизатор (со стойкой в сборе) — снятие/установка")
        self.assertIn("со стойкой в сборе", r["norm_features"]["composition"])

    def test_model_kept_and_extracted(self):
        r = norm("Замена салонного фильтра ВАЗ 2108,2114")
        self.assertIn("ваз", r["name_norm"])
        self.assertIn("ваз 2108", r["norm_features"]["car_model"])

    def test_su_not_merged_with_zamena(self):
        a = norm("Воздушный фильтр — снятие/установка")["name_norm"]
        b = norm("Замена воздушного фильтра")["name_norm"]
        self.assertNotEqual(a, b)   # разный состав работ, объединять нельзя

    def test_multi_action_flagged(self):
        self.assertEqual(norm("С/у, замена КПП, АКПП, РКПП")["norm_status"], "needs_review")


class TestMerges(unittest.TestCase):
    def test_brake_fluid(self):
        self.assertEqual(norm("Жидкость тормозная — замена")["name_norm"],
                         norm("Замена тормозной жидкости")["name_norm"])

    def test_coolant(self):
        self.assertEqual(norm("Жидкость охлаждающая — замена")["name_norm"],
                         norm("Замена охлаждающей жидкости")["name_norm"])

    def test_engine_oil(self):
        self.assertEqual(norm("Замена масла двигателя")["name_norm"],
                         norm("Замена моторного масла")["name_norm"])
        self.assertEqual(norm("Замена масла ДВС")["name_norm"],
                         norm("Замена моторного масла")["name_norm"])

    def test_akpp(self):
        self.assertEqual(norm("Масло в АКПП — замена")["name_norm"], "замена масла в акпп")


class TestFeatures(unittest.TestCase):
    def test_pair_and_axles(self):
        self.assertIn("пара", norm("Замена амортизаторов передних (пара)")["norm_features"]["quantity"])
        self.assertIn("2 оси", norm("Диагностика углов установки колес 2 оси")["norm_features"]["quantity"])

    def test_brands(self):
        r = norm("Замена фазовращателей опель или шевроле")
        self.assertEqual(r["norm_features"]["car_model"], ["опель", "шевроле"])

    def test_action(self):
        self.assertEqual(norm("Замена тормозной жидкости")["norm_features"]["action"], "замена")


class TestContract(unittest.TestCase):
    def test_deterministic(self):
        a = norm("Моторное масло (с фильтром) — замена")
        b = norm("Моторное масло (с фильтром) — замена")
        self.assertEqual(a, b)

    def test_input_not_mutated(self):
        rec = {"raw_name": "С/у защиты ДВС", "section_path": ["Двигатель"], "group_id": None}
        snapshot = dict(rec)
        normalize_name(rec["raw_name"], rec["section_path"], D)
        self.assertEqual(rec, snapshot)


if __name__ == "__main__":
    unittest.main(verbosity=2)