import { origin } from "@origin/ci";

origin({
  on: {
    pull_request: { branches: ["main"] },
    push: { branches: ["main"] },
  },
  jobs: {
    test: {
      image: "python:3.12",
      steps: [
        "python -m pip install -e . pytest",
        "python -m pytest tests",
        "python -m x_follow_cleanup sample-run --out-dir examples/sample-output",
      ],
    },
  },
});
