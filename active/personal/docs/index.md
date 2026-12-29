# Personal Configuration

Personal system configuration and dotfiles.

## NixOS Configuration

- [**calnix**](../calnix/README.md) - Complete NixOS system configuration
- [**calnix-bootstrap**](../calnix-bootstrap/docs/index.md) - ESP32 bootstrap console + idempotent Nix/Tailscale controller for new machines
  - [Environment Status](../calnix/ENVIRONMENT_STATUS.md) - Current environment state
  - [Test Status](../calnix/TEST_STATUS.md) - Configuration test results
  - Documentation:
    - [NPU Support](../calnix/docs/npu-support.md) - Neural Processing Unit configuration
    - [OBS Configuration](../calnix/docs/obs.md) - Open Broadcaster Software setup
  - [Copilot Instructions](../calnix/.github/copilot-instructions.md) - AI assistant guidelines for this project

## Related Documentation

- [Active Projects Overview](../../README.md) - All active projects
- [Development Philosophy](../../../PHILOSOPHY.md) - Core development principles that apply to system configuration
- [Repository Root](../../../README.md) - Complete megarepo structure

## Philosophy

The calnix configuration follows the megarepo's philosophy of:
- Reproducible environments (NixOS declarative configuration)
- Plain text configuration
- Version controlled system state
