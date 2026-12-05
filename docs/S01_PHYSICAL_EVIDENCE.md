# S01 evidence ledger: physical identity and timing
Status: research only, not measured G2 hardware. No target model change.

- Ambiq Apollo510B DS-A510B-1p1p0 June 2026, pp 2 and 34, reviewed page images: https://contentportal.ambiq.com/documents/20123/4530417/Apollo510B-SoC-Datasheet.pdf . 96/250 MHz CPU operating modes; 3.75 MiB TCM/system RAM; up to 4 MiB NVM; ITCM alias 0x10000000 and DTCM alias 0x30000000, Secure SW only with TrustZone enabled. Do not equate emulator MIPS with MHz, or add alias storage.
- Pinned Blackwall both board profiles: Cortex-M55, 10 MIPS initial, SysTick 1 MHz, chipRevision 35 (0x23) fixture, zero Info1 metadata fixture. Stock runtime later changes to 167 MIPS. Not measured physical settings or silicon identity.
- Public FCC filing index: https://fccid.io/2BFKR-G2/Internal-Photos/Internal-photos-8787893 document 8787893, 6 pages, available 2026-05-21. Photo PDF could not be retrieved in this research; index does not prove readable part markings.
- Independent community reverse engineering: https://github.com/kalanihelekunihi/evenRealities-openCFW reports Apollo510B per temple. Treat as corroborating hypothesis, not physical verification of user's device. No unique IDs, keys or dumps requested.
- Outstanding: readable package markings/board revisions for each temple, actual read-only part/SKU/revision (redact unique IDs), clock mode and measured timer/transfer intervals, NOR part and geometry, TrustZone state/permissions. No need to open or flash user's glasses for this research step. No physical equivalence approval until measured evidence.

Parallel lanes: alias shared backing (isolated, security unverified); virtual cadence (isolated, physical timing unverified); physical evidence ledger; stock NOR candidate. Stage acceptance remains sequential.

## Additional public evidence (2026-12-05)
- FCC exhibit index 8787893 lists SHA256 9f8f3d4455013a4961198b5436a35d9c400225ad5a714ce5b32fb58419b31081 and six pages. The actual photograph PDF remains unavailable; no package marking has been observed. https://fccid.io/2BFKR-G2/Internal-Photos/Internal-photos-8787893
- Even engineering post dated 2025-12-12 explicitly documents a physical inter-temple FPC link (HAO) and Bluetooth 5.4 external connectivity. Do not substitute an inter-temple BLE link in S04; electrical signaling and timing still unknown. https://www.evenrealities.com/es-US/blogs/even-insider/how-we-rebuilt-g2-from-the-inside-out
- Public reverse-engineering component list identifies MX25U25643G as candidate external NOR and Apollo510B per temple. Corroborates existing virtual identity profile, not a measured device: https://github.com/kalanihelekunihi/evenRealities-openCFW .
- Added exact pinned board identity inventory CI; comparison does not grant physical approval, even if all fields match.
