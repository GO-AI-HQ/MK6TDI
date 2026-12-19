# Phone-to-cloud scanner connection

Status: parked pending a supported scanner interface; retained as a future architecture proposal. No live OBDeleven transport or phone collector is deployed. The existing OBDeleven CSV import remains the working vehicle-data path.

A shared Wi-Fi network is not needed. The scanner communicates locally with an Android phone over Bluetooth. A phone collector sends decoded observations to MECHANIC over authenticated HTTPS using mobile data, including 5G. JARVIS reads the cloud observations; it does not open a Bluetooth connection from Cloud Run.

The intended collector is an Android companion app started by the owner, with a visible recording notification and Stop control. Android documents foreground connected-device services for maintaining Bluetooth communication. The collector would buffer a bounded amount of timestamped data during cellular loss, retry with session/sequence deduplication, and distinguish captured time from received time. Units, channel identifiers, controller versions and reading quality travel with each sample. A short-lived upload credential must be separate from both the dashboard password and the JARVIS read token.

OBDeleven 3 is supported by the manufacturer's Android applications. The reviewed manufacturer documentation explains live data inside those apps, community-supplied labels and chart sharing. A documented public API/SDK granting MECHANIC direct live access was not identified. That is an unresolved integration dependency, not proof that a partner interface does not exist. Bluetooth pairing alone does not establish compatibility with a third-party collector, and the two phone apps do not automatically exchange readings.

Before implementing an OBDeleven transport, obtain the supported SDK/API contract, allowed read operations and integration terms from the manufacturer. Establish whether the official app supplies a live feed or whether the companion app must own the adapter connection. Do not assume simultaneous independent connections work. Until this is established, retain the export workflow and do not advertise live streaming from this adapter. Standard OBD-II adapter support is not equivalent to full Volkswagen DSG/DPF coverage.

The bundled label pack is an independent description of 47 engine and 17 DSG export channels. Its controller bindings compare recorded module, software and hardware versions. Identity matching does not verify raw numbered channels. Candidate block numbers, unverified numeric aliases, unknown units and absent scaling definitions remain explicit; no complete OEM label corpus or OBDeleven bulk-import format is claimed.

Sources reviewed:
- https://developer.android.com/develop/connectivity/bluetooth/ble/ble-overview
- https://developer.android.com/develop/connectivity/bluetooth/ble/background
- https://support.obdeleven.com/en/articles/5605416-issues-connecting-to-the-vehicle-how-to-solve-this
- https://support.obdeleven.com/en/articles/11009883-what-is-live-data
- https://support.obdeleven.com/en/articles/5608818-charts
- https://obdeleven.com/live-data-labels
