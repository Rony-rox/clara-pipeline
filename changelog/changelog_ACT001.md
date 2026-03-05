# Changelog: Apex Fire Protection
**Account ID:** ACT001
**v1 created:** 2024-01-25T10:00:00Z
**v2 created:** 2024-01-25T14:30:00Z

## Changes (6 total)

### `business_hours.notes`
- **Old:** `null`
- **New:** `"Closed on federal holidays"`
- **Reason:** Client explicitly stated during onboarding: closed on federal holidays

### `office_address`
- **Old:** `null`
- **New:** `"4821 Industrial Blvd, Dallas TX 75201"`
- **Reason:** Address provided during onboarding call

### `emergency_definition`
- **Old:** `["active water flow from burst or leaking sprinkler head", "fire alarm actively going off"]`
- **New:** `["active water flow from burst or leaking sprinkler head", "fire alarm actively going off", "fire suppression system that has discharged"]`
- **Reason:** Client added: "A fire suppression system that has discharged counts as an emergency too"

### `emergency_routing_rules.primary.timeout_seconds`
- **Old:** `30`
- **New:** `45`
- **Reason:** Client said "the timeout should be 45 seconds now, not 30 — Dave sometimes takes a moment to pick up"

### `emergency_routing_rules.fallback_message`
- **Old:** `"Our team has been notified and someone will follow up with you shortly. Please stay safe."`
- **New:** `"Our team has been notified and a technician will contact you within 20 minutes. Please stay clear of the affected area."`
- **Reason:** Client provided exact wording to use when both transfers fail

### `integration_constraints`
- **Old:** `["Never create sprinkler emergency jobs in ServiceTrade automatically — Dave handles manually"]`
- **New:** `["Never create ANY jobs in ServiceTrade automatically — all job creation handled manually by team"]`
- **Reason:** Client expanded restriction: "don't create ANY jobs automatically for us — we'll handle all of that manually"
