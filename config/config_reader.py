import os
import yaml
from typing import Any, Dict


class ConfigReader:
    """Singleton config reader that loads and provides access to all configuration files."""

    _instance = None
    _config: Dict[str, Any] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_all_configs()
        return cls._instance

    def _load_all_configs(self) -> None:
        """Load all configuration files into a single config dictionary."""
        config_dir = os.path.join(os.path.dirname(__file__), "environment")
        env = os.getenv("TEST_ENV", "qa").lower()

        # Load base config
        base_config_path = os.path.join(config_dir, "config.yaml")
        if os.path.exists(base_config_path):
            with open(base_config_path, "r") as f:
                self._config.update(yaml.safe_load(f) or {})

        # Load environment-specific config
        env_config_path = os.path.join(config_dir, f"{env}.yaml")
        if os.path.exists(env_config_path):
            with open(env_config_path, "r") as f:
                self._config.update(yaml.safe_load(f) or {})

        # Override with environment variables
        self._override_from_env()

    def _override_from_env(self) -> None:
        """Override config values with environment variables if set."""
        env_mappings = {
            "APPIUM_URL": "appium.url",
            "APP_PATH": "app.path",
            "DEVICE_NAME": "device.name",
            "PLATFORM_VERSION": "device.platform_version",
            "UDID": "device.udid",
            "TEST_ENV": "environment",
        }
        for env_var, config_key in env_mappings.items():
            value = os.getenv(env_var)
            if value:
                keys = config_key.split(".")
                target = self._config
                for key in keys[:-1]:
                    target = target.setdefault(key, {})
                target[keys[-1]] = value

    def get(self, key: str, default: Any = None) -> Any:
        """Get a config value using dot notation. e.g. config.get('appium.url')"""
        keys = key.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
            if value is None:
                return default
        return value

    def get_all(self) -> Dict[str, Any]:
        """Return the entire config dictionary."""
        return self._config.copy()

    def reload(self) -> None:
        """Force reload all configuration."""
        self._config.clear()
        self._load_all_configs()
