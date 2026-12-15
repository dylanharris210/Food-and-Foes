import os
import sqlite3
import tempfile
import unittest

import game_data
import main


class TestPlayerFlow(unittest.TestCase):
    def test_correct_answer_awards_two_score(self):
        player = main.Player()
        _, answer, _ = player.start_interaction("bb", "easy")

        correct, _ = player.check_answer(answer)

        self.assertTrue(correct)
        self.assertEqual(player.points, 2)

    def test_wrong_answer_gains_no_score(self):
        player = main.Player()
        player.start_interaction("bb", "easy")

        correct, _ = player.check_answer("wrong")

        self.assertFalse(correct)
        self.assertEqual(player.points, 0)

    def test_stage_win_awards_revenue_and_advances_boss(self):
        class DummyApp:
            sync_run_stage = main.App.sync_run_stage
            get_current_stage = main.App.get_current_stage
            initialize_run_state = main.App.initialize_run_state
            complete_current_stage = main.App.complete_current_stage
            get_revenue_reward_for_current_stage = main.App.get_revenue_reward_for_current_stage

        app = DummyApp()
        app.run_state = game_data.build_run_state()
        app.current_enemy = None
        app.current_enemy_hp = 0
        app.sync_run_stage()
        expected_revenue = app.get_revenue_reward_for_current_stage()

        result = app.complete_current_stage()

        self.assertFalse(result["completed_run"])
        self.assertEqual(app.run_state["revenue"], expected_revenue)
        self.assertEqual(app.run_state["current_stage_index"], 1)
        self.assertEqual(app.run_state["current_enemy_code"], "gg")
        self.assertEqual(
            app.run_state["target_score"],
            game_data.get_stage_config(1, app.run_state["cycle_number"])["target_score"],
        )
        self.assertEqual(
            app.run_state["question_limit"],
            game_data.get_stage_config(1, app.run_state["cycle_number"])["question_limit"],
        )

    def test_purchase_shop_offer_spends_revenue_and_adds_owned_item(self):
        class DummyApp:
            purchase_shop_offer = main.App.purchase_shop_offer

        app = DummyApp()
        app.run_state = game_data.build_run_state()
        app.run_state["revenue"] = 25
        app.pending_shop_offers = [{
            "category": "items",
            "name": "Rolling Pin",
            "effect": "first answer gives +1 score",
            "price": 15,
        }]

        is_success, message = app.purchase_shop_offer(0)

        self.assertTrue(is_success)
        self.assertEqual(message, "Bought Rolling Pin.")
        self.assertEqual(app.run_state["revenue"], 10)
        self.assertEqual(app.run_state["owned_items"], ["Rolling Pin"])
        self.assertEqual(app.pending_shop_offers, [])

    def test_buying_spice_rack_assigns_stage_category_immediately(self):
        class DummyApp:
            purchase_shop_offer = main.App.purchase_shop_offer

        app = DummyApp()
        app.run_state = game_data.build_run_state()
        app.run_state["revenue"] = 30
        app.run_state["spice_rack_category"] = None
        app.pending_shop_offers = [{
            "category": "items",
            "name": "Spice Rack",
            "effect": "a random category receives +1 score each stage",
            "price": 20,
        }]

        is_success, message = app.purchase_shop_offer(0)

        self.assertTrue(is_success)
        self.assertEqual(message, "Bought Spice Rack.")
        self.assertIn(app.run_state["spice_rack_category"], {"food safety", "food science", "food nutrition", "food choice"})

    def test_prepare_shop_offers_excludes_owned_upgrades(self):
        class DummyApp:
            prepare_shop_offers = main.App.prepare_shop_offers

        app = DummyApp()
        app.run_state = game_data.build_run_state()
        app.run_state["owned_items"] = ["Rolling Pin", "Chef Timer", "Recipe Binder", "Clean Apron", "Spice Rack", "Chef's Hat"]
        app.run_state["owned_recipes"] = ["Safety Special", "Science Sampler", "Nutrition Guide", "Choice Board", "Chef's Signature"]
        app.run_state["owned_customers"] = ["Student Table"]
        app.pending_shop_offers = []

        offers = app.prepare_shop_offers()

        offer_names = {offer["name"] for offer in offers}
        self.assertNotIn("Rolling Pin", offer_names)
        self.assertNotIn("Safety Special", offer_names)
        self.assertNotIn("Student Table", offer_names)

    def test_reroll_shop_offers_spends_revenue(self):
        class DummyApp:
            prepare_shop_offers = main.App.prepare_shop_offers
            reroll_shop_offers = main.App.reroll_shop_offers

        app = DummyApp()
        app.run_state = game_data.build_run_state()
        app.run_state["revenue"] = 20
        app.pending_shop_offers = []

        is_success, message = app.reroll_shop_offers()

        self.assertTrue(is_success)
        self.assertEqual(message, "Shop rerolled for 5 revenue.")
        self.assertEqual(app.run_state["revenue"], 15)
        self.assertLessEqual(len(app.pending_shop_offers), 3)

    def test_clean_apron_makes_first_reroll_free(self):
        class DummyApp:
            prepare_shop_offers = main.App.prepare_shop_offers
            reroll_shop_offers = main.App.reroll_shop_offers

        app = DummyApp()
        app.run_state = game_data.build_run_state()
        app.run_state["revenue"] = 20
        app.run_state["owned_items"] = ["Clean Apron"]
        app.pending_shop_offers = []

        is_success, message = app.reroll_shop_offers()

        self.assertTrue(is_success)
        self.assertEqual(message, "Shop rerolled for 0 revenue.")
        self.assertEqual(app.run_state["revenue"], 20)

    def test_score_gain_uses_recipe_and_item_bonuses(self):
        class DummyApp:
            get_score_gain_for_question = main.App.get_score_gain_for_question

        app = DummyApp()
        app.run_state = game_data.build_run_state()
        app.run_state["owned_recipes"] = ["Safety Special"]
        app.run_state["owned_items"] = ["Rolling Pin", "Recipe Binder"]
        app.run_state["questions_used"] = 0

        score_gain = app.get_score_gain_for_question("food safety")

        base_score = app.run_state["score_per_correct_answer"]
        recipe_bonus = 1
        rolling_pin_bonus = 1
        binder_bonus = len(app.run_state["owned_recipes"])
        self.assertEqual(score_gain, base_score + recipe_bonus + rolling_pin_bonus + binder_bonus)

    def test_chefs_signature_doubles_first_answer_score(self):
        class DummyApp:
            get_score_gain_for_question = main.App.get_score_gain_for_question

        app = DummyApp()
        app.run_state = game_data.build_run_state()
        app.run_state["owned_recipes"] = ["Chef's Signature"]
        app.run_state["questions_used"] = 0

        score_gain = app.get_score_gain_for_question("food science")

        self.assertEqual(score_gain, app.run_state["score_per_correct_answer"] * 2)

    def test_stage_win_applies_customer_revenue_bonus(self):
        class DummyApp:
            sync_run_stage = main.App.sync_run_stage
            complete_current_stage = main.App.complete_current_stage
            get_revenue_reward_for_current_stage = main.App.get_revenue_reward_for_current_stage

        app = DummyApp()
        app.run_state = game_data.build_run_state()
        app.run_state["owned_customers"] = ["Student Table", "Food Critic"]
        app.current_enemy = None
        app.current_enemy_hp = 0
        app.sync_run_stage()
        expected_revenue = app.get_revenue_reward_for_current_stage()

        result = app.complete_current_stage()

        self.assertFalse(result["completed_run"])
        self.assertEqual(app.run_state["revenue"], expected_revenue)

    def test_stage_win_applies_loyal_customer_and_corporate_catering(self):
        class DummyApp:
            sync_run_stage = main.App.sync_run_stage
            complete_current_stage = main.App.complete_current_stage
            get_revenue_reward_for_current_stage = main.App.get_revenue_reward_for_current_stage
            get_current_stage = main.App.get_current_stage

        app = DummyApp()
        app.run_state = game_data.build_run_state()
        app.run_state["owned_customers"] = ["Student Table", "Corporate Catering", "Loyal Customer"]
        app.run_state["loyal_customer_active"] = True
        app.current_enemy = None
        app.current_enemy_hp = 0
        app.sync_run_stage()
        expected_revenue = app.get_revenue_reward_for_current_stage()

        result = app.complete_current_stage()

        self.assertFalse(result["completed_run"])
        self.assertEqual(app.run_state["revenue"], expected_revenue)

    def test_final_stage_awards_star_and_scales_next_cycle(self):
        class DummyApp:
            sync_run_stage = main.App.sync_run_stage
            complete_current_stage = main.App.complete_current_stage
            get_revenue_reward_for_current_stage = main.App.get_revenue_reward_for_current_stage

        app = DummyApp()
        app.run_state = game_data.build_run_state()
        app.current_enemy = None
        app.current_enemy_hp = 0
        app.sync_run_stage(3)

        result = app.complete_current_stage()

        self.assertFalse(result["completed_run"])
        self.assertTrue(result["completed_cycle"])
        self.assertEqual(app.run_state["michelin_stars"], 1)
        self.assertEqual(app.run_state["cycle_number"], 2)
        self.assertEqual(app.run_state["current_stage_index"], 0)
        self.assertEqual(app.run_state["target_score"], 13)

    def test_sync_run_stage_applies_chef_timer_bonus(self):
        class DummyApp:
            sync_run_stage = main.App.sync_run_stage

        app = DummyApp()
        app.run_state = game_data.build_run_state()
        app.run_state["owned_items"] = ["Chef Timer"]
        app.current_enemy = None
        app.current_enemy_hp = 0

        app.sync_run_stage(0)

        self.assertEqual(app.run_state["question_limit"], 9)

    def test_describe_owned_upgrades_lists_effects(self):
        run_state = game_data.build_run_state()
        run_state["owned_recipes"] = ["Safety Special"]
        run_state["owned_customers"] = ["Food Critic"]
        run_state["owned_items"] = ["Chef Timer"]

        lines = game_data.describe_owned_upgrades(run_state)

        joined = "\n".join(lines)
        self.assertIn("Safety Special: food safety answers gain +1 score", joined)
        self.assertIn("Food Critic: +10 revenue after each stage win", joined)
        self.assertIn("Chef Timer: +1 question limit in each stage", joined)

    def test_build_ingame_lines_shows_live_effects(self):
        run_state = game_data.build_run_state()
        run_state["owned_customers"] = ["Safety Inspector", "Student Table", "Celebrity Diner"]
        run_state["owned_items"] = ["Spice Rack", "Chef Timer", "Chef's Hat"]
        run_state["owned_recipes"] = ["Safety Special", "Chef's Signature"]
        run_state["safety_inspector_correct_this_cycle"] = 3
        run_state["spice_rack_category"] = "food science"
        run_state["correct_streak"] = 2
        current_stage = {"is_final_stage": True}

        lines = main.build_ingame_lines(run_state, score=12, current_stage=current_stage, include_effects=True)

        joined = "\n".join(lines)
        self.assertIn("Active effects:", joined)
        self.assertIn("Safety Special: food safety answers +1 score", joined)
        self.assertIn("Chef Timer: +1 question limit active", joined)
        self.assertIn("Chef's Signature: next correct answer x2", joined)
        self.assertIn("Chef's Hat streak: 2/3", joined)
        self.assertIn("Stage win revenue bonus: +5", joined)
        self.assertIn("Safety Inspector revenue multiplier: x1.3", joined)
        self.assertIn("Spice Rack category bonus: Food Science", joined)
        self.assertIn("Celebrity Diner: final boss revenue x2 active", joined)


class TestMichelinRunState(unittest.TestCase):
    def test_build_run_state_starts_on_first_miniboss(self):
        state = game_data.build_run_state()

        self.assertEqual(state["current_stage_index"], 0)
        self.assertEqual(state["current_enemy_code"], "bb")
        self.assertEqual(state["target_score"], 10)
        self.assertEqual(state["question_limit"], 8)
        self.assertEqual(state["revenue"], 0)
        self.assertEqual(state["owned_recipes"], [])

    def test_miniboss_target_increases_within_cycle(self):
        stage0 = game_data.get_stage_config(0, cycle_number=1)
        stage1 = game_data.get_stage_config(1, cycle_number=1)
        stage2 = game_data.get_stage_config(2, cycle_number=1)

        self.assertEqual(stage0["target_score"], 10)
        self.assertGreater(stage1["target_score"], stage0["target_score"])
        self.assertGreater(stage2["target_score"], stage1["target_score"])

    def test_cycle_scaling_eventually_exceeds_no_purchase_miniboss_cap(self):
        stage = game_data.get_stage_config(0, cycle_number=4)
        no_purchase_cap = (
            game_data.RUN_TEMPLATE["miniboss_question_limit"]
            * game_data.RUN_TEMPLATE["score_per_correct_answer"]
        )

        self.assertFalse(stage["is_final_stage"])
        self.assertGreater(stage["target_score"], no_purchase_cap)

    def test_cycle_scaling_eventually_exceeds_no_purchase_final_boss_cap(self):
        stage = game_data.get_stage_config(3, cycle_number=3)
        no_purchase_cap = (
            game_data.RUN_TEMPLATE["boss_question_limit"]
            * game_data.RUN_TEMPLATE["score_per_correct_answer"]
        )

        self.assertTrue(stage["is_final_stage"])
        self.assertGreater(stage["target_score"], no_purchase_cap)

    def test_cycle_scaling_uses_original_revenue_baseline(self):
        miniboss_stage = game_data.get_stage_config(0, cycle_number=3)
        final_stage = game_data.get_stage_config(3, cycle_number=3)

        self.assertEqual(miniboss_stage["revenue_reward"], 30)
        self.assertEqual(final_stage["revenue_reward"], 60)

    def test_reset_game_state_rebuilds_run_state(self):
        class DummyApp:
            initialize_run_state = main.App.initialize_run_state
            sync_run_stage = main.App.sync_run_stage
            reset_game_state = main.App.reset_game_state

        app = DummyApp()
        app.game_player = None
        app.current_enemy = "oo"
        app.current_enemy_hp = 1
        app.last_ingame_message = "stale"
        app.run_state = {
            "current_stage_index": 3,
            "current_enemy_code": "oo",
            "revenue": 99,
        }

        app.reset_game_state()

        self.assertIsInstance(app.game_player, main.Player)
        self.assertEqual(app.current_enemy, "bb")
        self.assertEqual(app.current_enemy_hp, game_data.ENEMY_BY_CODE["bb"]["hp"])
        self.assertEqual(app.last_ingame_message, "")
        self.assertEqual(app.run_state["current_stage_index"], 0)
        self.assertEqual(app.run_state["current_enemy_code"], "bb")
        self.assertEqual(app.run_state["target_score"], 10)
        self.assertEqual(app.run_state["question_limit"], 8)
        self.assertEqual(app.run_state["revenue"], 0)

    def test_combined_score_uses_points_and_stars(self):
        class DummyApp:
            get_combined_score = main.App.get_combined_score

        app = DummyApp()
        app.game_player = main.Player()
        app.game_player.points = 42
        app.run_state = game_data.build_run_state()
        app.run_state["michelin_stars"] = 3

        self.assertEqual(
            app.get_combined_score(),
            42 + (3 * game_data.SCORE_PER_MICHELIN_STAR),
        )

    def test_merge_run_state_preserves_saved_progress(self):
        class DummyApp:
            merge_run_state = main.App.merge_run_state

        app = DummyApp()
        saved_state = {
            "current_enemy_code": "cc",
            "fight_score": 7,
            "questions_used": 3,
            "revenue": 45,
            "owned_items": ["Chef Timer"],
            "pending_shop_offers": [{"name": "Food Critic", "category": "customers", "price": 20}],
        }

        merged = app.merge_run_state(saved_state)

        self.assertEqual(merged["current_stage_index"], 2)
        self.assertEqual(merged["current_stage_name"], "Cheddar Charger")
        self.assertEqual(merged["fight_score"], 7)
        self.assertEqual(merged["questions_used"], 3)
        self.assertEqual(merged["revenue"], 45)
        self.assertEqual(merged["owned_items"], ["Chef Timer"])
        self.assertEqual(merged["pending_shop_offers"][0]["name"], "Food Critic")

class TestSaveLoadGameState(unittest.TestCase):
    def test_save_and_load_round_trip(self):
        original_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmpdir:
            os.chdir(tmpdir)
            try:
                main.init_database()

                conn = sqlite3.connect("users.db")
                cursor = conn.cursor()
                cursor.execute("INSERT INTO schools (school_name) VALUES (?)", ("Test School",))
                school_id = cursor.lastrowid
                cursor.execute(
                    "INSERT INTO users (username, password, school_id) VALUES (?, ?, ?)",
                    ("tester", "pw", school_id),
                )
                user_id = cursor.lastrowid
                conn.commit()
                conn.close()

                player = main.Player()
                player.points = 8
                player.stage = 3
                player.current_enemy = "gg"
                player.current_attack = "Attack2"
                player.current_value = 2
                run_state = game_data.build_run_state()
                run_state["current_enemy_code"] = "cc"
                run_state["current_stage_index"] = 2
                run_state["current_stage_name"] = "Cheddar Charger"
                run_state["fight_score"] = 6
                run_state["questions_used"] = 2
                run_state["revenue"] = 35
                run_state["owned_items"] = ["Chef Timer"]
                run_state["owned_recipes"] = ["Safety Special"]
                run_state["pending_shop_offers"] = [
                    {"name": "VIP Investor", "category": "customers", "price": 30}
                ]

                saved = main.save_game_state(user_id, player, "cc", 41, run_state)
                self.assertTrue(saved)

                state = main.load_game_state(user_id)
                self.assertIsNotNone(state)
                self.assertEqual(state["points"], 8)
                self.assertEqual(state["stage"], 3)
                self.assertEqual(state["current_enemy_code"], "cc")
                self.assertEqual(state["run_state"]["fight_score"], 6)
                self.assertEqual(state["run_state"]["questions_used"], 2)
                self.assertEqual(state["run_state"]["revenue"], 35)
                self.assertEqual(state["run_state"]["owned_items"], ["Chef Timer"])
                self.assertEqual(state["run_state"]["owned_recipes"], ["Safety Special"])
                self.assertEqual(state["run_state"]["pending_shop_offers"][0]["name"], "VIP Investor")
            finally:
                os.chdir(original_cwd)

    def test_app_load_saved_game_prefers_run_state(self):
        original_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmpdir:
            os.chdir(tmpdir)
            try:
                main.init_database()

                conn = sqlite3.connect("users.db")
                cursor = conn.cursor()
                cursor.execute("INSERT INTO schools (school_name) VALUES (?)", ("Test School",))
                school_id = cursor.lastrowid
                cursor.execute(
                    "INSERT INTO users (username, password, school_id) VALUES (?, ?, ?)",
                    ("tester3", "pw", school_id),
                )
                user_id = cursor.lastrowid
                conn.commit()
                conn.close()

                player = main.Player()
                player.points = 12
                run_state = game_data.build_run_state()
                run_state["current_enemy_code"] = "cc"
                run_state["current_stage_index"] = 2
                run_state["current_stage_name"] = "Cheddar Charger"
                run_state["fight_score"] = 8
                run_state["questions_used"] = 4
                run_state["revenue"] = 50
                run_state["owned_items"] = ["Chef Timer"]
                run_state["pending_shop_offers"] = [
                    {"name": "Food Critic", "category": "customers", "price": 20}
                ]

                main.save_game_state(user_id, player, "cc", 0, run_state)

                class DummyApp:
                    load_saved_game = main.App.load_saved_game
                    merge_run_state = main.App.merge_run_state
                    initialize_run_state = main.App.initialize_run_state
                    sync_run_stage = main.App.sync_run_stage

                app = DummyApp()
                app.current_user_id = user_id
                app.game_player = main.Player()
                app.current_enemy = None
                app.current_enemy_hp = 0
                app.pending_shop_offers = [{"stale": True}]

                is_success, message = app.load_saved_game()

                self.assertTrue(is_success)
                self.assertEqual(message, main.GAME_LOADED_MESSAGE)
                self.assertEqual(app.game_player.points, 12)
                self.assertEqual(app.game_player.stage, 3)
                self.assertEqual(app.current_enemy, "cc")
                self.assertEqual(app.run_state["fight_score"], 8)
                self.assertEqual(app.run_state["questions_used"], 4)
                self.assertEqual(app.run_state["revenue"], 50)
                self.assertEqual(app.run_state["owned_items"], ["Chef Timer"])
                self.assertEqual(app.pending_shop_offers[0]["name"], "Food Critic")
            finally:
                os.chdir(original_cwd)

    def test_delete_saved_state_removes_row(self):
        original_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmpdir:
            os.chdir(tmpdir)
            try:
                main.init_database()

                conn = sqlite3.connect("users.db")
                cursor = conn.cursor()
                cursor.execute("INSERT INTO schools (school_name) VALUES (?)", ("Test School",))
                school_id = cursor.lastrowid
                cursor.execute(
                    "INSERT INTO users (username, password, school_id) VALUES (?, ?, ?)",
                    ("tester2", "pw", school_id),
                )
                user_id = cursor.lastrowid
                conn.commit()
                conn.close()

                player = main.Player()
                player.points = 4
                player.stage = 2
                main.save_game_state(user_id, player, "bb", 30)
                self.assertIsNotNone(main.load_game_state(user_id))

                deleted = main.delete_game_state(user_id)
                self.assertTrue(deleted)
                self.assertIsNone(main.load_game_state(user_id))
            finally:
                os.chdir(original_cwd)

    def test_update_user_best_score_only_updates_when_higher(self):
        original_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmpdir:
            os.chdir(tmpdir)
            try:
                main.init_database()

                conn = sqlite3.connect("users.db")
                cursor = conn.cursor()
                cursor.execute("INSERT INTO schools (school_name) VALUES (?)", ("Test School",))
                school_id = cursor.lastrowid
                cursor.execute(
                    "INSERT INTO users (username, password, school_id) VALUES (?, ?, ?)",
                    ("tester4", "pw", school_id),
                )
                user_id = cursor.lastrowid
                cursor.execute(
                    "INSERT INTO scores (user_id, score, category) VALUES (?, ?, ?)",
                    (user_id, 120, "Food"),
                )
                conn.commit()
                conn.close()

                changed_low = main.update_user_best_score(user_id, 100)
                changed_high = main.update_user_best_score(user_id, 150)

                self.assertFalse(changed_low)
                self.assertTrue(changed_high)

                conn = sqlite3.connect("users.db")
                cursor = conn.cursor()
                cursor.execute("SELECT MAX(score) FROM scores WHERE user_id = ?", (user_id,))
                best = cursor.fetchone()[0]
                conn.close()
                self.assertEqual(best, 150)
            finally:
                os.chdir(original_cwd)


if __name__ == "__main__":
    unittest.main()
