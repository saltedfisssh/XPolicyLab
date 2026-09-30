"""Subtask switches must not execute a stale action or reset another environment."""

from __future__ import annotations

import unittest

import numpy as np

from XPolicyLab.policy.starVLA.model import Model


class SubtaskConditioningTest(unittest.TestCase):
    def setUp(self):
        self.model = Model.__new__(Model)
        self.model.model_cfg = {"task_name": "fallback"}
        self.model.image_size = (2, 2)
        self.model.include_state = False
        self.model.execute_horizon = 16
        self.model.action_dim = 14
        self.model.obs_by_env = {}
        self.model.action_chunks_by_env = {}
        self.model.step_by_env = {}
        self.model.instruction_keys_by_env = {}
        self.inferences = []

        def infer(env_idx):
            self.inferences.append(env_idx)
            return np.full((50, 14), len(self.inferences), dtype=np.float32)

        self.model._infer_chunk = infer

    def obs(self, env_idx=0, **kwargs):
        return {
            "env_idx": env_idx,
            "instruction": "Build a tower.",
            "vision": {
                name: {"color": np.zeros((2, 2, 3), dtype=np.uint8)}
                for name in ("cam_head", "cam_left_wrist", "cam_right_wrist")
            },
            **kwargs,
        }

    def test_changed_identity_with_same_text_replans_only_that_environment(self):
        self.model.update_obs_batch([self.obs(i, current_subtask="Pick the cube.", subtask_id=1) for i in (0, 1)])
        self.model._next_action_vector(0)
        self.model._next_action_vector(1)
        self.model.update_obs_batch([self.obs(0, current_subtask="Pick the cube.", subtask_id=2)])
        np.testing.assert_array_equal(self.model._next_action_vector(0), np.full(14, 3))
        np.testing.assert_array_equal(self.model._next_action_vector(1), np.full(14, 2))
        self.assertEqual(self.inferences, [0, 1, 0])
        self.assertEqual(self.model.obs_by_env[0]["lang"], "Build a tower.\nCurrent subtask: Pick the cube.")

    def test_same_instruction_preserves_chunk_but_text_change_replans(self):
        self.model.update_obs(self.obs())
        self.model._next_action_vector(0)
        self.model.update_obs(self.obs())
        self.model._next_action_vector(0)
        self.assertEqual(self.inferences, [0])
        self.model.update_obs(self.obs(instruction="Return home."))
        self.model._next_action_vector(0)
        self.assertEqual(self.inferences, [0, 0])

    def test_reset_discards_instruction_identity_and_actions(self):
        self.model.update_obs(self.obs(subtask_id=1))
        self.model._next_action_vector(0)
        self.model.reset()
        self.assertFalse(self.model.instruction_keys_by_env)
        self.assertFalse(self.model.action_chunks_by_env)
        self.model.update_obs(self.obs(subtask_id=1))
        self.model._next_action_vector(0)
        self.assertEqual(self.inferences, [0, 0])

    def test_explicit_goal_and_empty_subtask_validation(self):
        converted = self.model._convert_obs(self.obs(task_goal="Goal", current_subtask="Move."))
        self.assertEqual(converted["lang"], "Goal\nCurrent subtask: Move.")
        with self.assertRaises(ValueError):
            self.model.update_obs(self.obs(current_subtask=" "))


if __name__ == "__main__":
    unittest.main()
