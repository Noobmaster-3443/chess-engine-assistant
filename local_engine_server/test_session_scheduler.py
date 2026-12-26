import random
import unittest

import session_scheduler as ss


class SessionSchedulerTests(unittest.TestCase):
    def test_default_100_games_50_percent_natural_streaks(self):
        state = ss.default_session_scheduler()
        self.assertEqual(state["total_games"], 100)
        self.assertEqual(state["win_rate"], 50)
        self.assertEqual(state["target_wins"], 50)
        self.assertEqual(state["target_losses"], 50)
        self.assertEqual(state["pattern"], "natural_streaks")
        self.assertEqual(len(state["queue"]), 100)
        self.assertEqual(state["queue"].count("win"), 50)
        self.assertEqual(state["queue"].count("loss"), 50)

    def test_strict_alternating_100_games_equal(self):
        state = ss.default_session_scheduler()
        ss.apply_config_update(state, {"pattern": "strict_alternating"})
        self.assertEqual(len(state["queue"]), 100)
        self.assertEqual(state["queue"].count("win"), 50)
        self.assertEqual(state["queue"].count("loss"), 50)
        for i, item in enumerate(state["queue"]):
            self.assertEqual(item, "win" if i % 2 == 0 else "loss")

    def test_auto_recalc_when_total_changes(self):
        state = ss.default_session_scheduler()
        ss.apply_config_update(state, {"total_games": 17})
        self.assertEqual(state["total_games"], 17)
        self.assertEqual(state["target_wins"], 9)
        self.assertEqual(state["target_losses"], 8)
        self.assertEqual(len(state["queue"]), 17)
        self.assertEqual(state["queue"].count("win"), 9)
        self.assertEqual(state["queue"].count("loss"), 8)

    def test_auto_recalc_with_70_percent_win_rate(self):
        state = ss.default_session_scheduler()
        ss.apply_config_update(state, {"total_games": 20, "win_rate": 70})
        self.assertEqual(state["target_wins"], 14)
        self.assertEqual(state["target_losses"], 6)
        self.assertEqual(len(state["queue"]), 20)
        self.assertEqual(state["queue"].count("win"), 14)
        self.assertEqual(state["queue"].count("loss"), 6)

    def test_manual_target_wins_syncs_losses_and_rate(self):
        state = ss.default_session_scheduler()
        ss.apply_config_update(state, {"total_games": 40, "target_wins": 28})
        self.assertEqual(state["target_wins"], 28)
        self.assertEqual(state["target_losses"], 12)
        self.assertEqual(state["win_rate"], 70)
        self.assertEqual(state["queue"].count("win"), 28)
        self.assertEqual(state["queue"].count("loss"), 12)

    def test_uneven_strict_alternating_avoids_trailing_dump(self):
        sched = ss.build_schedule(10, 7, pattern="strict_alternating")
        self.assertEqual(len(sched), 17)
        self.assertEqual(sched.count("win"), 10)
        self.assertEqual(sched.count("loss"), 7)
        # Should not dump 3 consecutive wins at the very end
        self.assertNotEqual(sched[-3:], ["win", "win", "win"])

    def test_weighted_spread_exact_counts(self):
        rng = random.Random(7)
        sched = ss.build_schedule(70, 30, pattern="weighted_spread", rng=rng)
        self.assertEqual(len(sched), 100)
        self.assertEqual(sched.count("win"), 70)
        self.assertEqual(sched.count("loss"), 30)
        # Every 20-game window should stay reasonably close to 14W/6L
        for i in range(0, 100, 20):
            win_cnt = sched[i : i + 20].count("win")
            self.assertGreaterEqual(win_cnt, 12)
            self.assertLessEqual(win_cnt, 16)

    def test_block_shuffled_exact_counts(self):
        rng = random.Random(42)
        sched = ss.build_schedule(50, 50, pattern="block_shuffled", rng=rng)
        self.assertEqual(len(sched), 100)
        self.assertEqual(sched.count("win"), 50)
        self.assertEqual(sched.count("loss"), 50)

    def test_natural_streaks_exact_counts_and_not_strict(self):
        rng = random.Random(123)
        sched = ss.build_schedule(50, 50, pattern="natural_streaks", rng=rng)
        self.assertEqual(len(sched), 100)
        self.assertEqual(sched.count("win"), 50)
        self.assertEqual(sched.count("loss"), 50)
        strict = ss.build_schedule(50, 50, pattern="strict_alternating")
        self.assertNotEqual(sched, strict)

    def test_full_run_switches_engine_each_game(self):
        state = ss.default_session_scheduler()
        ss.apply_config_update(
            state,
            {
                "enabled": True,
                "pattern": "strict_alternating",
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
            {
                "total_games": 4,
                "target_wins": 2,
                "target_losses": 2,
                "pattern": "strict_alternating",
            },
        )
        # Game 1 intended win, actually lost!
        self.assertEqual(state["current_target"], "win")
        ok, _ = ss.record_game_result(state, "loss", "g1")
        self.assertTrue(ok)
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
        self.assertIn(state["current_target"], ("win", "loss"))

    def test_shuffle_remaining_preserves_counts(self):
        state = ss.default_session_scheduler()
        ss.record_game_result(state, "win", "g1")
        ss.record_game_result(state, "loss", "g2")
        ss.shuffle_remaining(state, rng=random.Random(99))
        self.assertEqual(state["played"], 2)
        self.assertEqual(state["wins"], 1)
        self.assertEqual(state["losses"], 1)
        self.assertEqual(len(state["queue"]), 98)
        self.assertEqual(state["queue"].count("win"), 49)
        self.assertEqual(state["queue"].count("loss"), 49)

    def test_reset_clears_progress_and_keeps_settings(self):
        state = ss.default_session_scheduler()
        ss.apply_config_update(state, {"total_games": 20, "win_rate": 70, "pattern": "weighted_spread"})
        ss.record_game_result(state, "win", "g1")
        ss.record_game_result(state, "loss", "g2")
        ss.apply_config_update(state, {"reset": True})
        self.assertEqual(state["played"], 0)
        self.assertEqual(state["wins"], 0)
        self.assertEqual(state["losses"], 0)
        self.assertEqual(state["draws"], 0)
        self.assertEqual(state["total_games"], 20)
        self.assertEqual(state["win_rate"], 70)
        self.assertEqual(state["target_wins"], 14)
        self.assertEqual(state["target_losses"], 6)
        self.assertEqual(len(state["queue"]), 20)

    def test_public_status_includes_win_rate_and_upcoming_preview(self):
        state = ss.default_session_scheduler()
        pub = ss.build_public_status(state)
        self.assertEqual(pub["win_rate"], 50)
        self.assertEqual(len(pub["upcoming"]), 16)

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
