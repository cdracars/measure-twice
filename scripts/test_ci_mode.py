"""Protect exercise CI from being bypassed by forks or learner branches."""

import unittest

from ci_mode import ci_mode


class CIModeTest(unittest.TestCase):
    def test_only_designated_course_pushes_use_authoring_checks(self):
        for repository, branch, expected in [
            ("cdracars/measure-twice", "main", "authoring"),
            ("cdracars/measure-twice", "feat/learner-baseline-pilot", "authoring"),
            ("cdracars/measure-twice", "solutions", "exercises"),
            ("cdracars/measure-twice", "my-work", "exercises"),
            ("learner/measure-twice", "main", "exercises"),
            ("learner/measure-twice", "feat/learner-baseline-pilot", "exercises"),
        ]:
            with self.subTest(repository=repository, branch=branch):
                self.assertEqual(
                    ci_mode(
                        {
                            "GITHUB_REPOSITORY": repository,
                            "GITHUB_EVENT_NAME": "push",
                            "GITHUB_REF": f"refs/heads/{branch}",
                        }
                    ),
                    expected,
                )

    def test_only_same_repository_authoring_prs_to_main_are_exempt(self):
        for head_repo, head, base, expected in [
            ("cdracars/measure-twice", "feat/learner-baseline-pilot", "main", "authoring"),
            ("learner/measure-twice", "feat/learner-baseline-pilot", "main", "exercises"),
            ("cdracars/measure-twice", "solutions", "main", "exercises"),
            ("cdracars/measure-twice", "my-work", "main", "exercises"),
            ("cdracars/measure-twice", "feat/learner-baseline-pilot", "solutions", "exercises"),
        ]:
            with self.subTest(head_repo=head_repo, head=head, base=base):
                self.assertEqual(
                    ci_mode(
                        {
                            "GITHUB_REPOSITORY": "cdracars/measure-twice",
                            "GITHUB_EVENT_NAME": "pull_request",
                            "GITHUB_HEAD_REF": head,
                            "GITHUB_BASE_REF": base,
                            "PR_HEAD_REPOSITORY": head_repo,
                        }
                    ),
                    expected,
                )

    def test_missing_context_keeps_exercise_checks(self):
        self.assertEqual(ci_mode({}), "exercises")
