# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.1.0] - 2026-12-27

First version. The code comes from the development of
[Terraillon BLE](https://github.com/Zehir/terraillon-ble), and now works with any
scale.

### Added

- One history per person, shared by all the scales. Weighings are assigned on
  their own when a single person matches, and wait to be assigned otherwise.
- Follows any weight sensor. With Terraillon BLE, each weighing has its exact
  time, and none is lost while Home Assistant is off.
- Page linked from the device, and dashboard card: assign, correct and delete
  weighings, graph of everyone with a color per person, settings.
- Weight sensor and long-term statistic for each person, sensor counting the
  weighings to assign, and select entity to assign the latest one.
- `get_weighings`, `assign_weighing` and `delete_weighing` actions, and
  `people_weight_tracker_weighing` event.

[Unreleased]: https://github.com/Zehir/people-weight-tracker/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Zehir/people-weight-tracker/releases/tag/v0.1.0
