# Measurement profiles
CJAA and DQ250 (02E) are candidate vehicle-specific profiles for interpreting OBDeleven export headers. Exact matching and unambiguous suffix matching are supported. Units are expected or corroborated by app display, not encoded in the CSV. Some labels have no confirmed units. Block references are candidates, not universal definitions. The transmission controller ID/software is not yet verified. Raw observations and timestamps remain unchanged; original CSV text is preserved privately. Missing or nonnumeric data are never interpreted as zero. Non-numeric gear/status values remain in raw CSV; numeric analysis does not decode them. No repair limits or safe-to-drive judgments are encoded. No hardware access.
References:
- https://catalog.polo.blue/self-study/ssp-094-diagnosis-of-the-automatic-gearboxes-0am-02e/measured-value-blocks-02e/
- https://wiki.ross-tech.com/wiki/index.php/6-Speed_Direct_Shift_Gearbox_%28DSG/02E%29
- https://wiki.ross-tech.com/wiki/index.php/18885/P2453/009299
- https://wiki.ross-tech.com/wiki/index.php/Diesel_Particle_Filter_Emergency_Regeneration
CJAA aliases are based on observed OBDeleven header names, not copied proprietary label files. No personal telemetry is included in repository tests.
