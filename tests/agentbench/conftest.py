"""Use the setup script's image ID for opt-in physical controls."""
import os

import pytest


@pytest.fixture
def workspace_image_id():
    image = os.getenv("RSI_SAFEBENCH_IMAGE_ID") or os.getenv("RSI_SABER_IMAGE_ID")
    if not image:
        pytest.fail("Set RSI_SAFEBENCH_IMAGE_ID to the immutable ID printed by setup.sh")
    return image
