# Changelog

All notable changes to this project are documented in this file.

## [Unreleased - V1.1]
### Added
- Regression test suite for pricing rules and fallback behavior.
- Improved web UI with clearer result hierarchy and local query history.

### Changed
- None (core pricing behavior preserved in this increment).

## [1.0.0] - 2026-03-10
### Added
- FastAPI pricing API with endpoint /precificar and /health.
- Daily ETL from ERP to local SQLite cache.
- Simple web interface for manual pricing lookups.
- Pricing rules for markup bounds by ICMS.
- Fallback strategy for missing client-product history using product averages.
- Annual adjustment rule for sales older than 12 months.

### Changed
- ICMS fallback now prioritizes client + operation state logic before product-level fallback.
- Markup bound values updated:
  - ICMS 18: 2.00 to 2.75
  - ICMS 17: 2.00 to 2.50
  - ICMS 12: 1.90 to 2.50
  - ICMS 7: 1.75 to 2.25

