# Measurement profiles
CJAA and DQ250 (02E) are candidate vehicle-specific profiles for interpreting OBDeleven export headers. Exact matching and unambiguous suffix matching are supported. Units are expected or corroborated by app display, not encoded in the CSV. Some labels have no confirmed units. Block references are candidates, not universal definitions. Controller identities and versions are read from confirmed private records at runtime. Identity matching does not verify a numeric measuring-block definition. Raw observations and timestamps remain unchanged; original CSV text is preserved privately. Missing or nonnumeric data are never interpreted as zero. Non-numeric gear/status values remain in raw CSV; numeric analysis does not decode them. No repair limits or safe-to-drive judgments are encoded. No hardware access.
References:
- https://catalog.polo.blue/self-study/ssp-094-diagnosis-of-the-automatic-gearboxes-0am-02e/measured-value-blocks-02e/
- https://wiki.ross-tech.com/wiki/index.php/6-Speed_Direct_Shift_Gearbox_%28DSG/02E%29
- https://wiki.ross-tech.com/wiki/index.php/18885/P2453/009299
- https://wiki.ross-tech.com/wiki/index.php/Diesel_Particle_Filter_Emergency_Regeneration
CJAA aliases are based on observed OBDeleven header names, not copied proprietary label files. No personal telemetry is included in repository tests.

The bundled export-label pack contains 47 engine and 17 DSG descriptions. Authenticated GET /api/labels/bundle downloads the descriptions, expected-unit evidence, raw-numbered alias caveats and exact recorded controller bindings. Numbered aliases are separated from named export-header aliases; candidate block numbers do not become verified decoders. GET /api/profiles keeps its two-profile shape and adds per-profile bundle metadata.
