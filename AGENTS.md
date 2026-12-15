# Research agent instructions

Scope: this repository. Start with [README](README.md), [roadmap](ROADMAP.md), [research strategy](docs/13-research-strategy/README.md), [Human Lab V0](docs/13-research-strategy/human-lab-design.md) and [source index](docs/12-sources/README.md). Check current main and open pull requests before changes.

## Current phase
The owner received a working HHG10 pair on 2026-12-14; see [physical intake](docs/02-hardware/physical-intake-2026-12-14.md). Stages II–IV are merged. Full acceptance is not complete. The owner authorized initial BT-0 inventory on 2026-12-15 as documented in ROADMAP.md: local adapter/PnP inspection and passive BLE advertisements only. No tool-initiated connection, GATT writes, unknown commands, OTA, reset or settings changes. For BT-1A the owner clarified that 30 seconds is an application waiting budget and accepted OS-managed link negotiation and possible delayed system completion. The sole metadata-only inventory of a freshly reidentified Creator completed on 2026-12-15. Use no MaintainConnection, automatic retries or reconnects. Preserve the initial preflight and the observed results. The later BT-1B authorization covered one Creator session with Battery Level, the Airoha Notify CCCD and an allowlisted 0116 version request. That session is complete. New hardware sessions and commands require their own scope. See the [BT-1A record](docs/05-bluetooth-protocol/bt1a.md) and [BT-1B result](docs/05-bluetooth-protocol/bt1b.md). Authorized offline research may continue. Reference-acoustics data and ANC Bench are not Human hardware measurements or proof of device support. Active transport development, firmware modification and experimental hardware audio processing remain subject to the research strategy and owner approval.

## Evidence and reproducibility
- Distinguish CONFIRMED, REPORTED, HYPOTHESIS, UNVERIFIED and TODO. Specify what was confirmed: resource, APK code, offline experiment, simulation or hardware. Never treat a mock or SDK declaration as proof of device support.
- Record source ID, version/hash, exact class/method/offset, tool version, method, result and limitations. Keep unknown hardware properties unknown.
- Reuse existing offline tools and tests; consult [reproduction guide](docs/04-original-app/reproduce.md). Run `python -m unittest discover -s tests` from the root for the offline test suite. Report actual test execution and blockers.
- The 8 KiB reference bootcode is not a full firmware image. The absence of OTA in one APK is not evidence of its absence on hardware. Do not run the stock OTA sequence for reading.

## Artifacts and collaboration
- Keep APK/IPA, binary images, raw dumps, private traces, calibration, secrets, full decompiled listings, music, third-party audio datasets and third-party SDKs outside the public checkout. The separate local archive is described in the strategy and V0 design. Do not assume cloud working files persist. Git ignore is defense in depth, not a confidentiality boundary.
- Use a separate branch and focused commits/PRs, preserve concurrent research, check the latest base before merging. Update the relevant docs, sources, research log and roadmap. Do not rename existing sections without a migration reason.
- No hardware writes, undocumented command probing, external contact, spending or irreversible action without owner authorization and applicable safety gates. Before any firmware modification establish a demonstrated recovery route. First acoustic experiments are offline and on a fixture, never on a person's head.

For the detailed scope, use the current research request and repository strategy; this file does not authorize starting a new investigation.
