"""Read-only historical nomenclature adapter. See docs/LEGACY_MAPPING.md."""
import re

def canonical(value):
    if isinstance(value, str):
        return value if "/" in value else re.sub(r"(?i)(?<![a-z])dual(?![a-z])", "tdpcs", value)
    if isinstance(value, dict):
        return {canonical(k): canonical(v) for k,v in value.items()}
    if isinstance(value, (tuple,list)):
        return [canonical(v) for v in value]
    return value

def historical_arm(arm):
    return 'dual' if arm == 'tdpcs' else arm

def arm(arm):
    return 'tdpcs' if arm == 'dual' else arm
