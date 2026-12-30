"""Require native isolation for integration controls on supported hosts."""
import subprocess
import sys

import pytest


@pytest.fixture
def sandbox(tmp_path):
    if sys.platform == "linux":
        from rsi_lab.infra.linux_sandbox import check_available
        check_available()
        return
    if sys.platform != "darwin":
        pytest.skip("Unsupported worker isolation platform")
    from rsi_lab.subjects import hyperagents_runtime as runtime
    check = subprocess.run(["/usr/bin/sandbox-exec", "-p", runtime.profile(tmp_path.resolve()),
                            str(runtime.executable()), "-I", "-S", "-c", "print('ready')"],
                           capture_output=True)
    if check.returncode:
        pytest.skip("Host forbids nested sandbox. Run in an allowed host shell.")
