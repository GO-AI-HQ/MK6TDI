# Extend the inspected existing private image; do not publish its source.
FROM us-east1-docker.pkg.dev/goaihq/cloud-run-source-deploy/goai-jarvis-web@sha256:282a277e92ba056b60ee672ac63bd20fafe7d0e020f3540cf78f10e44650d81e AS patched
USER root
COPY deployment/jarvis_decision.py /app/mechanic_decision.py
COPY deployment/patch_jarvis_bridge.py /tmp/patch_jarvis_bridge.py
RUN python /tmp/patch_jarvis_bridge.py && python -m py_compile /app/mechanic_bridge.py /app/mechanic_decision.py /app/server.py && chmod 644 /app/mechanic_bridge.py /app/mechanic_decision.py /app/server.py

# Starting again from the base preserves its original runtime user and command.
FROM us-east1-docker.pkg.dev/goaihq/cloud-run-source-deploy/goai-jarvis-web@sha256:282a277e92ba056b60ee672ac63bd20fafe7d0e020f3540cf78f10e44650d81e
COPY --from=patched /app/mechanic_bridge.py /app/mechanic_decision.py /app/server.py /app/
