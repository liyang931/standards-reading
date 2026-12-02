# Verification Core (development)
The canonical primitives are in verification_core.py. Both standalone skills ship byte-identical copies in scripts/ for compatibility. CI rejects drift. Update the canonical file first, then copy it to both skill directories. Legacy input schemas, lifecycle engines and gate contracts are still distinct; consolidation is incremental, not complete.
