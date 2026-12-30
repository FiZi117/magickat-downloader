#!/bin/bash
# Removes Magickat Downloader from Linux:  bash "For Linux/uninstall.sh"
# It asks first. Your downloads are always kept.
cd "$(dirname "${BASH_SOURCE[0]}")" && exec python3 uninstall.py
