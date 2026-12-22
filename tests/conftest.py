"""pytest 公共配置：启用仓库内的 custom_components 加载。"""

from __future__ import annotations

import pytest

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """所有用例自动开启自定义集成加载。"""
    yield
