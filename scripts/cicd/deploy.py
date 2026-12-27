"""Deploy and verify an existing CN archive. Never build or select the latest release."""

from run import DEPLOY_STEPS, main

if __name__ == "__main__":
    raise SystemExit(main(DEPLOY_STEPS))
