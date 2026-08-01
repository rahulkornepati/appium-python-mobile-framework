"""
Device Capability Profiles.

This directory stores auto-generated capability profiles for each connected device.
Profiles are generated automatically by ``DeviceCapabilityManager`` and persisted
as JSON files named ``<udid>.json``.

These profiles eliminate the need for manual capability management — the framework
auto-discovers device properties and generates the required Appium capabilities.

Contents:
  - ``<emulator-5554>.json``   — Example Android Emulator profile
  - ``<R58N51XXXXX>.json``     — Example real device profile

Note:
  Editing these files is safe; changes will be picked up on the next test run.
  To force re-discovery, delete the profile file or call
  ``DeviceCapabilityManager.invalidate_cache(udid)``.
"""
