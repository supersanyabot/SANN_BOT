import json
import logging
import os

config = {}


def load_config(config_file="config.json"):
    if os.path.exists(config_file):
        with open(config_file, "r", encoding="utf-8") as file:
            return json.load(file)
    raise FileNotFoundError(f"Config file not found: {config_file}")


config_file = "config.json"

try:
    config = load_config(config_file)
except FileNotFoundError as e:
    logging.warning("loadconfig: %s", e)
