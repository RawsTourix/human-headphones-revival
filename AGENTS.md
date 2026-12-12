# Research agent instructions

Scope: this repository. Start with [README](README.md), [roadmap](ROADMAP.md), [research strategy](docs/13-research-strategy/README.md), [Human Lab V0](docs/13-research-strategy/human-lab-design.md) and [source index](docs/12-sources/README.md). Check current main and open pull requests before changes.

## Current phase
Physical headphones have not yet been accepted or examined. Await the owner's next research instruction. Stage II is merged (PR #4). Preparation and authorized offline APK/bootcode analysis, archive organization, mock investigation and architecture design are compatible with the strategy. Independent reference-acoustics data preparation and design for ANC are documented in [acoustic data](docs/07-dsp-and-anc/acoustic-data.md); these are not Human device simulation or proof of ANC support. Active device simulation and physical transport implementation are deferred until device acceptance and explicit authorization. No physical operations or new firmware features now.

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
