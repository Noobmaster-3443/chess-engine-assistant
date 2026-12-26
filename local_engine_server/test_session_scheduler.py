import random
import unittest

import session_scheduler as ss


class SessionSchedulerTests(unittest.TestCase):
    def test_strict_alternating_100_games(self):
        state = ss.default_session_scheduler()
        self.assertEqual(state["total_games"], 100)
        self.assertEqual(state["target_wins"], 50)
        self.assertEqual(state["target_losses"], 50)
        self.assertEqual(state["current_target"], "win")
        self.assertEqual(len(state["queue"]), 100)
        self.assertEqual(state["queue"].count("win"), 50)
        self.assertEqual(state["queue"].count("loss"), 50)
        for i, item in enumerate(state["queue"]):
            self.assertEqual(item, "win" if i % 2 == 0 else "loss")

    def test_strict_alternating_full_run_switches_engine_each_game(self):
        state = ss.default_session_scheduler()
        ss.apply_config_update(
            state,
            {
                "enabled": True,
                "win_engine_id": "eng_win",
                "lose_engine_id": "eng_lose",
            },
            valid_engine_ids={"eng_win", "eng_lose"},
        )
        for i in range(100):
            expected_target = "win" if i % 2 == 0 else "loss"
            expected_engine = "eng_win" if expected_target == "win" else "eng_lose"
            target = ss.start_game(state, f"g_{i}")
            self.assertEqual(target, expected_target)
            self.assertEqual(ss.select_engine_id(state), expected_engine)
            ok, status = ss.record_game_result(state, expected_target, f"g_{i}")
            self.assertTrue(ok)
            self.assertEqual(status, "completed" if i == 99 else "recorded")

        self.assertTrue(ss.is_session_complete(state))
        self.assertEqual(state["played"], 100)
        self.assertEqual(state["wins"], 50)
        self.assertEqual(state["losses"], 50)
        self.assertEqual(state["draws"], 0)

    def test_idempotent_duplicate_game_end(self):
        state = ss.default_session_scheduler()
        ss.start_game(state, "g_dup")
        ok1, st1 = ss.record_game_result(state, "win", "g_dup")
        ok2, st2 = ss.record_game_result(state, "win", "g_dup")
        self.assertTrue(ok1)
        self.assertEqual(st1, "recorded")
        self.assertFalse(ok2)
        self.assertEqual(st2, "duplicate")
        self.assertEqual(state["played"], 1)
        self.assertEqual(state["wins"], 1)

    def test_rebalance_after_unexpected_loss_and_draw(self):
        state = ss.default_session_scheduler()
        ss.apply_config_update(
            state,
            {"total_games": 4, "target_wins": 2, "target_losses": 2},
        )
        # Game 1 intended win, actually lost!
        self.assertEqual(state["current_target"], "win")
        ok, _ = ss.record_game_result(state, "loss", "g1")
        self.assertTrue(ok)
        # Remaining: 2 wins, 1 loss -> should schedule win next and stay alternating
        self.assertEqual(state["wins"], 0)
        self.assertEqual(state["losses"], 1)
        self.assertEqual(state["queue"].count("win"), 2)
        self.assertEqual(state["queue"].count("loss"), 1)
        self.assertEqual(state["current_target"], "win")

        # Game 2 draws
        ok, _ = ss.record_game_result(state, "draw", "g2")
        self.assertTrue(ok)
        self.assertEqual(state["draws"], 1)
        self.assertEqual(state["played"], 2)
        # Next target should be opposite of last_target ("win" -> "loss") or higher remaining
        self.assertIn(state["current_target"], ("win", "loss"))

    def test_block_shuffled_stays_balanced(self):
        rng = random.Random(42)
        sched = ss.build_schedule(50, 50, pattern="block_shuffled", rng=rng)
        self.assertEqual(len(sched), 100)
        self.assertEqual(sched.count("win"), 50)
        self.assertEqual(sched.count("loss"), 50)
        # Every block of 4 must have exactly 2 wins and 2 losses
        for idx in range(0, 100, 4):
            block = sched[idx : idx + 4]
            self.assertEqual(block.count("win"), 2)
            self.assertEqual(block.count("loss"), 2)

    def test_reset_clears_progress(self):
        state = ss.default_session_scheduler()
        ss.record_game_result(state, "win", "g1")
        ss.record_game_result(state, "loss", "g2")
        ss.apply_config_update(state, {"reset": True})
        self.assertEqual(state["played"], 0)
        self.assertEqual(state["wins"], 0)
        self.assertEqual(state["losses"], 0)
        self.assertEqual(state["draws"], 0)
        self.assertEqual(state["current_target"], "win")
        self.assertEqual(len(state["queue"]), 100)

    def test_invalid_engine_id_cleared_on_validation(self):
        state = ss.default_session_scheduler()
        ss.apply_config_update(
            state,
            {"win_engine_id": "missing", "lose_engine_id": "eng_b"},
            valid_engine_ids={"eng_b"},
        )
        self.assertEqual(state["win_engine_id"], "")
        self.assertEqual(state["lose_engine_id"], "eng_b")


if __name__ == "__main__":
    unittest.main()
