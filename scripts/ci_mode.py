"""Choose course-authoring checks only for explicitly designated course refs."""

import os

COURSE_REPOSITORY = "cdracars/measure-twice"
AUTHORING_BRANCHES = {"main", "feat/learner-baseline-pilot"}


def ci_mode(env):
    if env.get("GITHUB_REPOSITORY") != COURSE_REPOSITORY:
        return "exercises"
    if env.get("GITHUB_EVENT_NAME") == "pull_request":
        authoring = (
            env.get("GITHUB_BASE_REF") == "main"
            and env.get("GITHUB_HEAD_REF") in AUTHORING_BRANCHES
            and env.get("PR_HEAD_REPOSITORY") == COURSE_REPOSITORY
        )
    elif env.get("GITHUB_EVENT_NAME") == "push":
        authoring = env.get("GITHUB_REF") in {
            f"refs/heads/{branch}" for branch in AUTHORING_BRANCHES
        }
    else:
        return "exercises"
    return "authoring" if authoring else "exercises"


if __name__ == "__main__":
    print(f"mode={ci_mode(os.environ)}")
